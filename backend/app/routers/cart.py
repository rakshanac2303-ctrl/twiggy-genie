from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from ..schemas import CartItemAddIn, CartItemUpdateIn, CartOut
from ..services import cart as cart_service

router = APIRouter(prefix="/api/cart", tags=["cart"])


@router.get("/{user_id}", response_model=CartOut)
def read_cart(user_id: str, db: Session = Depends(get_db)):
    cart = cart_service.get_or_create_cart(db, user_id)
    return cart_service.serialize_cart(db, cart)


@router.post("/{user_id}/items", response_model=CartOut)
def add_cart_item(user_id: str, payload: CartItemAddIn, db: Session = Depends(get_db)):
    return cart_service.add_item_to_cart(
        db,
        user_id=user_id,
        dish_id=payload.dish_id,
        quantity=payload.quantity,
        allow_allergen_override=payload.allow_allergen_override,
    )


@router.patch("/{user_id}/items/{item_id}", response_model=CartOut)
def patch_cart_item(
    user_id: str, item_id: int, payload: CartItemUpdateIn, db: Session = Depends(get_db)
):
    return cart_service.update_cart_item(
        db, user_id=user_id, item_id=item_id, quantity=payload.quantity
    )


@router.delete("/{user_id}/items/{item_id}", response_model=CartOut)
def delete_cart_item(user_id: str, item_id: int, db: Session = Depends(get_db)):
    return cart_service.update_cart_item(db, user_id=user_id, item_id=item_id, quantity=0)


@router.delete("/{user_id}", response_model=CartOut)
def clear_user_cart(user_id: str, db: Session = Depends(get_db)):
    return cart_service.clear_cart(db, user_id)
