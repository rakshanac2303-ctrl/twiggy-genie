from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Dish
from ..schemas import DishOut
from ..services import catalog

router = APIRouter(prefix="/api/dishes", tags=["dishes"])


@router.get("/search", response_model=list[DishOut])
def search_dishes(
    city: str | None = None,
    cuisine: str | None = None,
    restaurant_id: str | None = None,
    query: str | None = None,
    diet: str | None = Query(default=None, description="veg | jain | egg | nonveg"),
    veg_type: str | None = None,
    jain_only: bool | None = None,
    exclude_allergens: list[str] | None = Query(
        default=None, description="Allergen codes to exclude (comma-separated or repeated params)"
    ),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    max_price: int | None = Query(default=None, ge=1),
    max_prep_minutes: int | None = Query(default=None, ge=1),
    max_eta_minutes: int | None = Query(default=None, ge=1),
    only_open: bool = True,
    user_lat: float | None = None,
    user_lng: float | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    excluded = catalog.normalize_allergens(exclude_allergens)
    return catalog.search_dishes(
        db,
        city=city,
        cuisine=cuisine,
        restaurant_id=restaurant_id,
        query=query,
        diet=diet,
        veg_type=veg_type,
        jain_only=jain_only,
        exclude_allergens=excluded,
        min_spice=min_spice,
        max_spice=max_spice,
        max_price=max_price,
        max_prep_minutes=max_prep_minutes,
        max_eta_minutes=max_eta_minutes,
        only_open=only_open,
        user_lat=user_lat,
        user_lng=user_lng,
        limit=limit,
    )


@router.get("/{dish_id}", response_model=DishOut)
def get_dish(
    dish_id: str,
    user_lat: float | None = None,
    user_lng: float | None = None,
    db: Session = Depends(get_db),
):
    dish = db.get(Dish, dish_id.strip().upper())
    if dish is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dish '{dish_id}' not found.",
        )
    return catalog.dish_to_out(db, dish, user_lat=user_lat, user_lng=user_lng, include_eta=True)
