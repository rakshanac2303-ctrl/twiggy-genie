from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from ..schemas import ProfileIn, ProfileOut
from ..services import cart as cart_service

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("/{user_id}", response_model=ProfileOut)
def read_profile(user_id: str, db: Session = Depends(get_db)):
    prof = cart_service.get_or_create_profile(db, user_id)
    return cart_service.profile_to_out(prof)


@router.put("/{user_id}", response_model=ProfileOut)
def save_profile(user_id: str, payload: ProfileIn, db: Session = Depends(get_db)):
    return cart_service.update_profile(db, user_id, payload)
