from __future__ import annotations

import json
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Cart, CartItem, Dish, Restaurant, UserProfile
from ..schemas import CartItemOut, CartOut, ProfileIn, ProfileOut
from .audit import log_event
from .catalog import estimate_travel, normalize_allergens


def get_or_create_profile(db: Session, user_id: str) -> UserProfile:
    prof = db.get(UserProfile, user_id)
    if prof is None:
        prof = UserProfile(
            id=user_id,
            diet="veg",
            allergens_json="[]",
            city="Bengaluru",
            delivery_address="",
        )
        db.add(prof)
        db.commit()
        db.refresh(prof)
    return prof


def profile_to_out(prof: UserProfile) -> ProfileOut:
    return ProfileOut(
        id=prof.id,
        diet=prof.diet,  # type: ignore[arg-type]
        allergens=normalize_allergens(json.loads(prof.allergens_json or "[]")),
        city=prof.city,
        delivery_address=prof.delivery_address,
        lat=prof.lat,
        lng=prof.lng,
        budget=prof.budget,
        updated_at=prof.updated_at,
    )


def update_profile(db: Session, user_id: str, payload: ProfileIn) -> ProfileOut:
    prof = get_or_create_profile(db, user_id)
    prof.diet = payload.diet
    prof.allergens_json = json.dumps(normalize_allergens(payload.allergens))
    prof.city = payload.city.strip()
    prof.delivery_address = payload.delivery_address.strip()
    prof.lat = payload.lat
    prof.lng = payload.lng
    prof.budget = payload.budget
    db.commit()
    db.refresh(prof)
    return profile_to_out(prof)


def get_or_create_cart(db: Session, user_id: str) -> Cart:
    cart = db.scalar(select(Cart).where(Cart.user_id == user_id))
    if cart is None:
        cart = Cart(id=f"C-{uuid.uuid4().hex[:12]}", user_id=user_id, restaurant_id=None)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def serialize_cart(db: Session, cart: Cart) -> CartOut:
    rest = db.get(Restaurant, cart.restaurant_id) if cart.restaurant_id else None
    items_out: list[CartItemOut] = []
    subtotal = 0
    item_count = 0
    max_prep = 0
    for ci in sorted(cart.items, key=lambda x: x.id):
        dish = ci.dish
        line_total = dish.price * ci.quantity
        subtotal += line_total
        item_count += ci.quantity
        max_prep = max(max_prep, dish.prep_minutes)
        items_out.append(
            CartItemOut(
                id=ci.id,
                dish_id=dish.id,
                dish_name=dish.name,
                veg_type=dish.veg_type,  # type: ignore[arg-type]
                jain_friendly=dish.jain_friendly,
                spice_level=dish.spice_level,
                allergens=dish.allergens,
                unit_price=dish.price,
                quantity=ci.quantity,
                line_total=line_total,
                prep_minutes=dish.prep_minutes,
            )
        )

    eta_minutes = None
    if rest is not None and items_out:
        prof = db.get(UserProfile, cart.user_id)
        _, travel_min = estimate_travel(
            db, rest, prof.lat if prof else None, prof.lng if prof else None
        )
        eta_minutes = max_prep + travel_min

    return CartOut(
        user_id=cart.user_id,
        restaurant_id=rest.id if rest else None,
        restaurant_name=rest.name if rest else None,
        restaurant_city=rest.city if rest else None,
        restaurant_is_open=rest.is_open if rest else None,
        items=items_out,
        subtotal_inr=subtotal,
        total_inr=subtotal,
        item_count=item_count,
        eta_minutes=eta_minutes,
        high_value_threshold=settings.high_value_threshold,
        requires_high_value_reconfirm=subtotal > settings.high_value_threshold,
    )


def add_item_to_cart(
    db: Session,
    *,
    user_id: str,
    dish_id: str,
    quantity: int = 1,
    allow_allergen_override: bool = False,
) -> CartOut:
    norm_id = dish_id.strip().upper()
    dish = db.get(Dish, norm_id)
    if dish is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dish '{norm_id}' not found.",
        )

    rest = db.get(Restaurant, dish.restaurant_id)
    if rest is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{dish.restaurant_id}' not found.",
        )

    # Hard commerce rule: closed restaurants must never accept orders/cart additions.
    if not rest.is_open:
        log_event(
            db,
            user_id=user_id,
            action="add_to_cart",
            outcome="REJECTED_CLOSED_RESTAURANT",
            details={"dish_id": dish.id, "restaurant_id": rest.id},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Restaurant '{rest.name}' ({rest.id}) is currently closed and cannot take orders.",
        )

    # Check user allergen profile safety guard (blocks unless explicitly overridden).
    allergen_override_conflicts: list[str] = []
    prof = db.get(UserProfile, user_id)
    if prof is not None:
        user_allergens = set(normalize_allergens(json.loads(prof.allergens_json or "[]")))
        conflicts = sorted(user_allergens.intersection(dish.allergens))
        if conflicts and not allow_allergen_override:
            log_event(
                db,
                user_id=user_id,
                action="add_to_cart",
                outcome="REJECTED_ALLERGEN_CONFLICT",
                details={"dish_id": dish.id, "conflicts": conflicts},
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Blocked for safety: '{dish.name}' ({dish.id}) contains allergen(s) "
                    f"{', '.join(conflicts)} listed in user profile."
                ),
            )
        if conflicts and allow_allergen_override:
            allergen_override_conflicts = conflicts

    cart = get_or_create_cart(db, user_id)
    if cart.items and cart.restaurant_id and cart.restaurant_id != rest.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cart already contains items from '{cart.restaurant_id}'. "
                "Clear your cart before adding dishes from another restaurant."
            ),
        )

    cart.restaurant_id = rest.id
    existing = db.scalar(
        select(CartItem).where(CartItem.cart_id == cart.id, CartItem.dish_id == dish.id)
    )
    if existing is not None:
        existing.quantity += quantity
        existing.unit_price_snapshot = dish.price
    else:
        db.add(
            CartItem(
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=quantity,
                unit_price_snapshot=dish.price,
            )
        )
    log_event(
        db,
        user_id=user_id,
        action="add_to_cart",
        outcome="OK_ALLERGEN_OVERRIDE" if allergen_override_conflicts else "OK",
        details={
            "dish_id": dish.id,
            "restaurant_id": rest.id,
            "quantity": quantity,
            **(
                {"allergen_override_conflicts": allergen_override_conflicts}
                if allergen_override_conflicts
                else {}
            ),
        },
    )
    db.commit()
    db.refresh(cart)
    return serialize_cart(db, cart)


def update_cart_item(db: Session, *, user_id: str, item_id: int, quantity: int) -> CartOut:
    cart = get_or_create_cart(db, user_id)
    item = db.scalar(select(CartItem).where(CartItem.id == item_id, CartItem.cart_id == cart.id))
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found.")
    if quantity <= 0:
        db.delete(item)
    else:
        item.quantity = quantity
    db.flush()
    remaining = db.scalar(select(CartItem.id).where(CartItem.cart_id == cart.id).limit(1))
    if remaining is None:
        cart.restaurant_id = None
    db.commit()
    db.refresh(cart)
    return serialize_cart(db, cart)


def clear_cart(db: Session, user_id: str) -> CartOut:
    cart = get_or_create_cart(db, user_id)
    for item in list(cart.items):
        db.delete(item)
    cart.restaurant_id = None
    db.commit()
    db.refresh(cart)
    return serialize_cart(db, cart)
