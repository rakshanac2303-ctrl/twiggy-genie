from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..db import get_db
from ..schemas import (
    ConfirmTokenIn,
    ConfirmTokenOut,
    OrderOut,
    OrderPlaceIn,
    QuoteIn,
    QuoteOut,
)
from ..services import orders as order_service

router = APIRouter(prefix="/api", tags=["orders"])


@router.post("/orders/quote", response_model=QuoteOut)
def create_quote(payload: QuoteIn, db: Session = Depends(get_db)):
    return order_service.quote_order(db, payload)


@router.post("/orders/confirm", response_model=ConfirmTokenOut)
def confirm_quote(payload: ConfirmTokenIn, db: Session = Depends(get_db)):
    return order_service.confirm_quote_token(
        db,
        user_id=payload.user_id,
        confirmation_token=payload.confirmation_token,
        high_value_confirmed=payload.high_value_confirmed,
    )


@router.post("/orders", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def place_order(payload: OrderPlaceIn, db: Session = Depends(get_db)):
    return order_service.place_order(
        db,
        user_id=payload.user_id,
        confirmation_token=payload.confirmation_token,
        idempotency_key=payload.idempotency_key,
    )


@router.get("/orders/{order_id}", response_model=OrderOut)
def get_order(order_id: str, db: Session = Depends(get_db)):
    order = order_service.get_order(db, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    return order


@router.get("/users/{user_id}/orders", response_model=list[OrderOut])
def list_orders(user_id: str, db: Session = Depends(get_db)):
    return order_service.list_user_orders(db, user_id)
