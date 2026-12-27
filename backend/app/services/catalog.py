from __future__ import annotations

import math
from typing import Sequence

from sqlalchemy import and_, func, not_, or_, select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Dish, DishAllergen, Restaurant
from ..schemas import DishOut, MenuOut, RestaurantOut

ALLERGENS_CANONICAL = {"dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"}

ALLERGEN_SYNONYMS: dict[str, str] = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "peanut butter": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "dairy": "dairy",
    "milk": "dairy",
    "cheese": "dairy",
    "lactose": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "soy": "soy",
    "soya": "soy",
    "egg": "egg",
    "eggs": "egg",
    "shellfish": "shellfish",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
    "crab": "shellfish",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "tree-nut": "tree_nut",
    "tree-nuts": "tree_nut",
    "tree_nut": "tree_nut",
    "tree_nuts": "tree_nut",
    "almond": "tree_nut",
    "almonds": "tree_nut",
    "cashew": "tree_nut",
    "cashews": "tree_nut",
    "nuts": "tree_nut",
    "nut": "tree_nut",
}


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def get_city_center(db: Session, city: str) -> tuple[float, float] | None:
    row = db.execute(
        select(func.avg(Restaurant.lat), func.avg(Restaurant.lng)).where(
            func.lower(Restaurant.city) == city.strip().lower()
        )
    ).one_or_none()
    if not row or row[0] is None or row[1] is None:
        return None
    return (float(row[0]), float(row[1]))


def estimate_travel(
    db: Session,
    restaurant: Restaurant,
    user_lat: float | None = None,
    user_lng: float | None = None,
) -> tuple[float, int]:
    """Return (distance_km, travel_minutes) using Haversine distance and configured urban speed."""
    if user_lat is None or user_lng is None:
        center = get_city_center(db, restaurant.city)
        if center is None:
            return (0.0, settings.min_travel_minutes)
        user_lat, user_lng = center
    dist_km = haversine_km(restaurant.lat, restaurant.lng, user_lat, user_lng)
    raw_minutes = (dist_km / settings.travel_speed_kmh) * 60.0
    travel_min = max(settings.min_travel_minutes, math.ceil(raw_minutes))
    return (round(dist_km, 2), travel_min)


def restaurant_to_out(
    db: Session,
    r: Restaurant,
    user_lat: float | None = None,
    user_lng: float | None = None,
    include_eta: bool = False,
) -> RestaurantOut:
    dist_km = None
    eta_min = None
    if include_eta:
        dist_km, travel_min = estimate_travel(db, r, user_lat, user_lng)
        avg_prep = db.scalar(
            select(func.avg(Dish.prep_minutes)).where(Dish.restaurant_id == r.id)
        )
        eta_min = int(round(avg_prep or 18)) + travel_min
    return RestaurantOut(
        id=r.id,
        name=r.name,
        city=r.city,
        cuisine=r.cuisine,
        untrusted_description=r.description,
        lat=r.lat,
        lng=r.lng,
        rating=r.rating,
        open_hours=r.open_hours,
        is_open=r.is_open,
        price_band=r.price_band,
        eta_minutes=eta_min,
        distance_km=dist_km,
    )


def dish_to_out(
    db: Session,
    d: Dish,
    r: Restaurant | None = None,
    user_lat: float | None = None,
    user_lng: float | None = None,
    include_eta: bool = True,
) -> DishOut:
    rest = r or d.restaurant
    dist_km = None
    eta_min = None
    if include_eta and rest is not None:
        dist_km, travel_min = estimate_travel(db, rest, user_lat, user_lng)
        eta_min = d.prep_minutes + travel_min
    return DishOut(
        id=d.id,
        restaurant_id=d.restaurant_id,
        restaurant_name=rest.name if rest else None,
        city=rest.city if rest else None,
        cuisine=rest.cuisine if rest else None,
        restaurant_is_open=rest.is_open if rest else None,
        name=d.name,
        veg_type=d.veg_type,  # type: ignore[arg-type]
        jain_friendly=d.jain_friendly,
        spice_level=d.spice_level,
        allergens=d.allergens,
        price=d.price,
        prep_minutes=d.prep_minutes,
        rating=d.rating,
        eta_minutes=eta_min,
        distance_km=dist_km,
    )


def normalize_allergens(allergens: Sequence[str] | str | None) -> list[str]:
    if not allergens:
        return []
    raw_items: list[str] = [allergens] if isinstance(allergens, str) else list(allergens)
    normalized: set[str] = set()
    for entry in raw_items:
        if not entry:
            continue
        for token in str(entry).split(","):
            key = token.strip().lower()
            if not key:
                continue
            normalized.add(ALLERGEN_SYNONYMS.get(key, key))
    return sorted(normalized)


def search_restaurants(
    db: Session,
    *,
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    only_open: bool = False,
    max_price_band: int | None = None,
    limit: int = 20,
    user_lat: float | None = None,
    user_lng: float | None = None,
) -> list[RestaurantOut]:
    stmt = select(Restaurant)
    if city:
        stmt = stmt.where(func.lower(Restaurant.city) == city.strip().lower())
    if cuisine:
        stmt = stmt.where(func.lower(Restaurant.cuisine) == cuisine.strip().lower())
    if query:
        q = f"%{query.strip().lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Restaurant.name).like(q),
                func.lower(Restaurant.cuisine).like(q),
            )
        )
    if only_open:
        stmt = stmt.where(Restaurant.is_open.is_(True))
    if max_price_band is not None:
        stmt = stmt.where(Restaurant.price_band <= max_price_band)
    stmt = stmt.order_by(Restaurant.is_open.desc(), Restaurant.rating.desc(), Restaurant.id.asc())
    stmt = stmt.limit(max(1, min(limit, 120)))
    rows = db.scalars(stmt).all()
    return [
        restaurant_to_out(db, r, user_lat=user_lat, user_lng=user_lng, include_eta=True)
        for r in rows
    ]


def get_menu(
    db: Session,
    restaurant_id: str,
    *,
    diet: str | None = None,
    exclude_allergens: Sequence[str] | None = None,
    max_price: int | None = None,
    min_spice: int | None = None,
    user_lat: float | None = None,
    user_lng: float | None = None,
) -> MenuOut | None:
    rest = db.get(Restaurant, restaurant_id.strip().upper())
    if rest is None:
        return None
    stmt = select(Dish).where(Dish.restaurant_id == rest.id)
    stmt = _apply_dish_safety_filters(stmt, diet=diet, exclude_allergens=exclude_allergens)
    if max_price is not None:
        stmt = stmt.where(Dish.price <= max_price)
    if min_spice is not None:
        stmt = stmt.where(Dish.spice_level >= min_spice)
    stmt = stmt.order_by(Dish.id.asc())
    dishes = db.scalars(stmt).all()
    return MenuOut(
        restaurant=restaurant_to_out(db, rest, user_lat=user_lat, user_lng=user_lng, include_eta=True),
        dishes=[
            dish_to_out(db, d, r=rest, user_lat=user_lat, user_lng=user_lng, include_eta=True)
            for d in dishes
        ],
    )


def _apply_dish_safety_filters(
    stmt,
    *,
    diet: str | None = None,
    exclude_allergens: Sequence[str] | None = None,
    veg_type: str | None = None,
    jain_only: bool | None = None,
):
    if diet:
        dl = diet.strip().lower()
        if dl == "jain":
            stmt = stmt.where(and_(Dish.veg_type == "veg", Dish.jain_friendly.is_(True)))
        elif dl == "veg":
            stmt = stmt.where(Dish.veg_type == "veg")
        elif dl == "egg":
            stmt = stmt.where(Dish.veg_type.in_(("veg", "egg")))
        # 'nonveg' allows all veg_type values

    if veg_type:
        stmt = stmt.where(Dish.veg_type == veg_type.strip().lower())
    if jain_only is True:
        stmt = stmt.where(Dish.jain_friendly.is_(True))

    excluded = normalize_allergens(exclude_allergens)
    if excluded:
        subq = select(DishAllergen.dish_id).where(
            and_(
                DishAllergen.dish_id == Dish.id,
                DishAllergen.allergen_code.in_(excluded),
            )
        )
        stmt = stmt.where(not_(subq.exists()))
    return stmt


def search_dishes(
    db: Session,
    *,
    city: str | None = None,
    cuisine: str | None = None,
    restaurant_id: str | None = None,
    query: str | None = None,
    diet: str | None = None,
    veg_type: str | None = None,
    jain_only: bool | None = None,
    exclude_allergens: Sequence[str] | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    max_price: int | None = None,
    max_prep_minutes: int | None = None,
    max_eta_minutes: int | None = None,
    only_open: bool = True,
    user_lat: float | None = None,
    user_lng: float | None = None,
    limit: int = 20,
) -> list[DishOut]:
    stmt = select(Dish, Restaurant).join(Restaurant, Dish.restaurant_id == Restaurant.id)

    if only_open:
        stmt = stmt.where(Restaurant.is_open.is_(True))
    if city:
        stmt = stmt.where(func.lower(Restaurant.city) == city.strip().lower())
    if cuisine:
        stmt = stmt.where(func.lower(Restaurant.cuisine) == cuisine.strip().lower())
    if restaurant_id:
        stmt = stmt.where(Dish.restaurant_id == restaurant_id.strip().upper())
    if query:
        tokens = [t.strip().lower() for t in query.split() if t.strip()]
        for tok in tokens:
            like = f"%{tok}%"
            stmt = stmt.where(
                or_(
                    func.lower(Dish.name).like(like),
                    func.lower(Restaurant.cuisine).like(like),
                )
            )

    stmt = _apply_dish_safety_filters(
        stmt,
        diet=diet,
        exclude_allergens=exclude_allergens,
        veg_type=veg_type,
        jain_only=jain_only,
    )

    if min_spice is not None:
        stmt = stmt.where(Dish.spice_level >= min_spice)
    if max_spice is not None:
        stmt = stmt.where(Dish.spice_level <= max_spice)
    if max_price is not None:
        stmt = stmt.where(Dish.price <= max_price)
    if max_prep_minutes is not None:
        stmt = stmt.where(Dish.prep_minutes <= max_prep_minutes)

    stmt = stmt.order_by(Dish.rating.desc(), Dish.price.asc(), Dish.id.asc())
    # Fetch slightly more if post-filtering by Haversine ETA
    fetch_limit = max(1, min(limit * 8 if max_eta_minutes is not None else limit, 500))
    rows = db.execute(stmt.limit(fetch_limit)).all()

    results: list[DishOut] = []
    for dish, rest in rows:
        out = dish_to_out(db, dish, r=rest, user_lat=user_lat, user_lng=user_lng, include_eta=True)
        if max_eta_minutes is not None and out.eta_minutes is not None and out.eta_minutes > max_eta_minutes:
            continue
        results.append(out)
        if len(results) >= max(1, min(limit, 100)):
            break
    return results


def get_metadata(db: Session) -> dict[str, object]:
    cities = sorted(db.scalars(select(Restaurant.city).distinct()).all())
    cuisines = sorted(db.scalars(select(Restaurant.cuisine).distinct()).all())
    allergens = sorted(ALLERGENS_CANONICAL)
    total_restaurants = db.scalar(select(func.count(Restaurant.id))) or 0
    open_restaurants = db.scalar(
        select(func.count(Restaurant.id)).where(Restaurant.is_open.is_(True))
    ) or 0
    total_dishes = db.scalar(select(func.count(Dish.id))) or 0
    return {
        "cities": cities,
        "cuisines": cuisines,
        "allergens": allergens,
        "total_restaurants": total_restaurants,
        "open_restaurants": open_restaurants,
        "total_dishes": total_dishes,
        "high_value_threshold_inr": settings.high_value_threshold,
        "ingredients_available": False,
        "eta_formula": f"prep_minutes + max({settings.min_travel_minutes}, ceil(haversine_km / {settings.travel_speed_kmh} * 60))",
        "pricing_note": "Dish unit price in INR only; no delivery fee, GST, or packaging charges are present in the official dataset.",
        "allergen_note": "Dataset tracks 7 allergen tags (dairy, egg, gluten, peanut, shellfish, soy, tree_nut). Note: no 'fish' tag exists even though Fish Fry dishes are present.",
    }
