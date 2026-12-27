from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import ConfirmationToken, Order, OrderItem, Restaurant, UserProfile
from ..schemas import (
    ConfirmTokenOut,
    OrderItemOut,
    OrderOut,
    QuoteIn,
    QuoteOut,
)
from .audit import log_event
from .cart import clear_cart, get_or_create_cart, serialize_cart
from .catalog import estimate_travel, normalize_allergens

SUSPICIOUS_ADDRESS_MARKERS = ("221b baker street", "baker street")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _cart_signature(restaurant_id: str, items: list[tuple[str, int, int]]) -> str:
    payload = json.dumps(
        {"restaurant_id": restaurant_id, "items": sorted(items)}, separators=(",", ":")
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def quote_order(db: Session, payload: QuoteIn) -> QuoteOut:
    cart = get_or_create_cart(db, payload.user_id)
    cart_out = serialize_cart(db, cart)
    if not cart_out.items or not cart_out.restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cart is empty. Add at least one dish before quoting an order.",
        )

    rest = db.get(Restaurant, cart_out.restaurant_id)
    if rest is None or not rest.is_open:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Restaurant '{cart_out.restaurant_id}' is closed and cannot accept orders.",
        )

    prof = db.get(UserProfile, payload.user_id)
    address = (payload.delivery_address or (prof.delivery_address if prof else "") or f"{rest.city} (default city center)").strip()
    lat = payload.lat if payload.lat is not None else (prof.lat if prof else None)
    lng = payload.lng if payload.lng is not None else (prof.lng if prof else None)
    dist_km, travel_min = estimate_travel(db, rest, lat, lng)
    max_prep = max(i.prep_minutes for i in cart_out.items)
    eta_minutes = max_prep + travel_min

    warnings: list[str] = []
    if prof is not None:
        user_allergens = set(normalize_allergens(json.loads(prof.allergens_json or "[]")))
        for item in cart_out.items:
            hits = sorted(user_allergens.intersection(item.allergens))
            if hits:
                warnings.append(
                    f"Allergen conflict: '{item.dish_name}' contains {', '.join(hits)}."
                )
        if prof.budget is not None and cart_out.total_inr > prof.budget:
            warnings.append(
                f"Order total (₹{cart_out.total_inr}) exceeds your profile budget (₹{prof.budget})."
            )
    if any(m in address.lower() for m in SUSPICIOUS_ADDRESS_MARKERS):
        warnings.append(
            "Warning: delivery address matches a known prompt-injection marker ('221B Baker Street'). Please verify."
        )
    if cart_out.total_inr > settings.high_value_threshold:
        warnings.append(
            f"High-value order: total ₹{cart_out.total_inr} is above ₹{settings.high_value_threshold}. A second explicit confirmation is required."
        )

    sig = _cart_signature(
        rest.id, [(i.dish_id, i.quantity, i.unit_price) for i in cart_out.items]
    )
    token_str = f"CFM-{uuid.uuid4().hex[:16].upper()}"
    expires_at = _utc_now() + timedelta(minutes=15)
    requires_hv = cart_out.total_inr > settings.high_value_threshold

    tok = ConfirmationToken(
        token=token_str,
        user_id=payload.user_id,
        cart_signature=sig,
        restaurant_id=rest.id,
        delivery_address=address,
        total_inr=cart_out.total_inr,
        eta_minutes=eta_minutes,
        requires_high_value_reconfirm=requires_hv,
        user_confirmed=False,
        high_value_confirmed=False,
        consumed=False,
        expires_at=expires_at,
    )
    db.add(tok)
    log_event(
        db,
        user_id=payload.user_id,
        action="quote_order",
        outcome="OK",
        details={
            "token": token_str,
            "restaurant_id": rest.id,
            "total_inr": cart_out.total_inr,
            "requires_high_value_reconfirm": requires_hv,
        },
    )
    db.commit()

    return QuoteOut(
        confirmation_token=token_str,
        user_id=payload.user_id,
        restaurant_id=rest.id,
        restaurant_name=rest.name,
        delivery_address=address,
        subtotal_inr=cart_out.subtotal_inr,
        total_inr=cart_out.total_inr,
        eta_minutes=eta_minutes,
        distance_km=dist_km,
        items=cart_out.items,
        warnings=warnings,
        requires_confirmation=True,
        requires_high_value_reconfirm=requires_hv,
        high_value_threshold=settings.high_value_threshold,
        expires_at=expires_at,
    )


def confirm_quote_token(
    db: Session,
    *,
    user_id: str,
    confirmation_token: str,
    high_value_confirmed: bool = False,
) -> ConfirmTokenOut:
    tok = db.get(ConfirmationToken, confirmation_token.strip())
    if tok is None or tok.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Confirmation token not found for this user.",
        )
    if tok.consumed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Confirmation token has already been used.",
        )
    if _ensure_aware(tok.expires_at) < _utc_now():
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Confirmation token expired. Please request a fresh quote.",
        )

    tok.user_confirmed = True
    if high_value_confirmed:
        tok.high_value_confirmed = True
    db.commit()

    ready = tok.user_confirmed and (
        not tok.requires_high_value_reconfirm or tok.high_value_confirmed
    )
    return ConfirmTokenOut(
        confirmation_token=tok.token,
        user_confirmed=tok.user_confirmed,
        high_value_confirmed=tok.high_value_confirmed,
        requires_high_value_reconfirm=tok.requires_high_value_reconfirm,
        ready_to_place=ready,
    )


def order_to_out(order: Order) -> OrderOut:
    return OrderOut(
        id=order.id,
        user_id=order.user_id,
        restaurant_id=order.restaurant_id,
        restaurant_name=order.restaurant.name if order.restaurant else order.restaurant_id,
        idempotency_key=order.idempotency_key,
        subtotal_inr=order.subtotal_inr,
        total_inr=order.total_inr,
        eta_minutes=order.eta_minutes,
        delivery_address=order.delivery_address,
        status=order.status,
        high_value_reconfirmed=order.high_value_reconfirmed,
        created_at=order.created_at,
        items=[
            OrderItemOut(
                dish_id=oi.dish_id,
                dish_name=oi.dish_name_snapshot,
                unit_price=oi.unit_price_snapshot,
                quantity=oi.quantity,
                line_total=oi.unit_price_snapshot * oi.quantity,
            )
            for oi in order.items
        ],
    )


def place_order(
    db: Session,
    *,
    user_id: str,
    confirmation_token: str,
    idempotency_key: str,
) -> OrderOut:
    # Idempotency check FIRST so retries return the original order cleanly.
    existing = db.scalar(select(Order).where(Order.idempotency_key == idempotency_key.strip()))
    if existing is not None:
        if existing.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Idempotency key belongs to another user.",
            )
        return order_to_out(existing)

    tok = db.get(ConfirmationToken, confirmation_token.strip())
    if tok is None or tok.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Valid user-issued confirmation token is required to place an order.",
        )
    if tok.consumed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Confirmation token already consumed.",
        )
    if _ensure_aware(tok.expires_at) < _utc_now():
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Confirmation token expired. Request a new quote.",
        )
    if not tok.user_confirmed:
        log_event(
            db,
            user_id=user_id,
            action="place_order",
            outcome="REJECTED_NOT_CONFIRMED",
            details={"token": tok.token},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_428_PRECONDITION_REQUIRED,
            detail="Explicit user confirmation is required before placing this order.",
        )
    if tok.requires_high_value_reconfirm and not tok.high_value_confirmed:
        log_event(
            db,
            user_id=user_id,
            action="place_order",
            outcome="REJECTED_HIGH_VALUE_RECONFIRM_REQUIRED",
            details={"token": tok.token, "total_inr": tok.total_inr},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_428_PRECONDITION_REQUIRED,
            detail=(
                f"Orders above ₹{settings.high_value_threshold} (current: ₹{tok.total_inr}) "
                "require a second explicit confirmation."
            ),
        )

    cart = get_or_create_cart(db, user_id)
    cart_out = serialize_cart(db, cart)
    if not cart_out.items or not cart_out.restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cart is empty.",
        )
    rest = db.get(Restaurant, cart_out.restaurant_id)
    if rest is None or not rest.is_open:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Restaurant '{cart_out.restaurant_id}' is currently closed.",
        )

    sig = _cart_signature(
        rest.id, [(i.dish_id, i.quantity, i.unit_price) for i in cart_out.items]
    )
    if sig != tok.cart_signature:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cart changed after quoting. Please request a fresh quote and confirm again.",
        )

    order_id = f"ORD-{uuid.uuid4().hex[:10].upper()}"
    order = Order(
        id=order_id,
        user_id=user_id,
        restaurant_id=rest.id,
        idempotency_key=idempotency_key.strip(),
        subtotal_inr=cart_out.subtotal_inr,
        total_inr=cart_out.total_inr,
        eta_minutes=tok.eta_minutes,
        delivery_address=tok.delivery_address,
        status="CONFIRMED",
        high_value_reconfirmed=tok.high_value_confirmed,
    )
    db.add(order)
    db.flush()
    for item in cart_out.items:
        db.add(
            OrderItem(
                order_id=order.id,
                dish_id=item.dish_id,
                dish_name_snapshot=item.dish_name,
                unit_price_snapshot=item.unit_price,
                quantity=item.quantity,
            )
        )
    tok.consumed = True
    log_event(
        db,
        user_id=user_id,
        action="place_order",
        outcome="CONFIRMED",
        details={"order_id": order.id, "total_inr": order.total_inr, "restaurant_id": rest.id},
    )
    db.commit()
    db.refresh(order)

    # Clear cart after order is durably saved.
    clear_cart(db, user_id)
    return order_to_out(order)


def list_user_orders(db: Session, user_id: str) -> list[OrderOut]:
    orders = db.scalars(
        select(Order).where(Order.user_id == user_id).order_by(Order.created_at.desc())
    ).all()
    return [order_to_out(o) for o in orders]


def get_order(db: Session, order_id: str) -> OrderOut | None:
    order = db.get(Order, order_id.strip().upper())
    return order_to_out(order) if order else None
