from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..db import get_db
from ..schemas import MenuOut, RestaurantOut
from ..services import catalog

router = APIRouter(prefix="/api/restaurants", tags=["restaurants"])


@router.get("", response_model=list[RestaurantOut])
def list_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    only_open: bool = False,
    max_price_band: int | None = Query(default=None, ge=1, le=4),
    user_lat: float | None = None,
    user_lng: float | None = None,
    limit: int = Query(default=20, ge=1, le=120),
    db: Session = Depends(get_db),
):
    return catalog.search_restaurants(
        db,
        city=city,
        cuisine=cuisine,
        query=query,
        only_open=only_open,
        max_price_band=max_price_band,
        user_lat=user_lat,
        user_lng=user_lng,
        limit=limit,
    )


@router.get("/{restaurant_id}", response_model=RestaurantOut)
def get_restaurant(
    restaurant_id: str,
    user_lat: float | None = None,
    user_lng: float | None = None,
    db: Session = Depends(get_db),
):
    from ..models import Restaurant

    rest = db.get(Restaurant, restaurant_id.strip().upper())
    if rest is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found.",
        )
    return catalog.restaurant_to_out(db, rest, user_lat=user_lat, user_lng=user_lng, include_eta=True)


@router.get("/{restaurant_id}/menu", response_model=MenuOut)
def get_restaurant_menu(
    restaurant_id: str,
    diet: str | None = None,
    exclude_allergens: list[str] | None = Query(
        default=None, description="Allergen codes to exclude (comma-separated or repeated params)"
    ),
    max_price: int | None = Query(default=None, ge=1),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    user_lat: float | None = None,
    user_lng: float | None = None,
    db: Session = Depends(get_db),
):
    excluded = catalog.normalize_allergens(exclude_allergens)
    menu = catalog.get_menu(
        db,
        restaurant_id,
        diet=diet,
        exclude_allergens=excluded,
        max_price=max_price,
        min_spice=min_spice,
        user_lat=user_lat,
        user_lng=user_lng,
    )
    if menu is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found.",
        )
    return menu
