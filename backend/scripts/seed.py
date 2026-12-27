from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import delete, func, select

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings  # noqa: E402
from app.db import SessionLocal, init_db  # noqa: E402
from app.models import Allergen, Dish, DishAllergen, Restaurant  # noqa: E402


class RestaurantSeed(BaseModel):
    id: str = Field(pattern=r"^R\d{3}$")
    name: str = Field(min_length=1)
    city: str = Field(min_length=1)
    cuisine: str = Field(min_length=1)
    description: str = Field(min_length=1)
    lat: float
    lng: float
    rating: float = Field(ge=0, le=5)
    open_hours: str = Field(pattern=r"^\d{2}:\d{2}-\d{2}:\d{2}$")
    is_open: bool
    price_band: int = Field(ge=1, le=4)


class DishSeed(BaseModel):
    id: str = Field(pattern=r"^D\d{4}$")
    restaurant_id: str = Field(pattern=r"^R\d{3}$")
    name: str = Field(min_length=1)
    veg_type: Literal["veg", "egg", "nonveg"]
    jain_friendly: bool
    spice_level: int = Field(ge=0, le=5)
    allergens: list[str]
    price: int = Field(gt=0)
    prep_minutes: int = Field(gt=0)
    rating: float = Field(ge=0, le=5)


def seed_database(dataset_dir: Path | None = None) -> dict[str, int]:
    ds = (dataset_dir or settings.dataset_dir).resolve()
    restaurants_path = ds / "restaurants.json"
    dishes_path = ds / "dishes.json"

    if not restaurants_path.exists() or not dishes_path.exists():
        raise FileNotFoundError(f"Expected restaurants.json and dishes.json in {ds}")

    raw_restaurants = json.loads(restaurants_path.read_text(encoding="utf-8"))
    raw_dishes = json.loads(dishes_path.read_text(encoding="utf-8"))

    try:
        restaurants = [RestaurantSeed.model_validate(r) for r in raw_restaurants]
        dishes = [DishSeed.model_validate(d) for d in raw_dishes]
    except ValidationError as exc:
        raise ValueError(f"Dataset validation failed:\n{exc}") from exc

    rest_ids = {r.id for r in restaurants}
    orphans = [d.id for d in dishes if d.restaurant_id not in rest_ids]
    if orphans:
        raise ValueError(f"Found orphan dishes referencing missing restaurants: {orphans[:10]}")

    all_allergens = sorted({a for d in dishes for a in d.allergens})
    expected_allergen_links = sum(len(set(d.allergens)) for d in dishes)

    init_db()
    with SessionLocal() as db:
        # Upsert restaurants (preserve raw descriptions verbatim — never modify dataset text).
        for r in restaurants:
            existing = db.get(Restaurant, r.id)
            if existing is None:
                db.add(Restaurant(**r.model_dump()))
            else:
                for k, v in r.model_dump().items():
                    setattr(existing, k, v)

        # Upsert canonical allergen codes.
        for code in all_allergens:
            if db.get(Allergen, code) is None:
                db.add(Allergen(code=code))
        db.flush()

        # Upsert dishes and replace dish_allergens links cleanly inside the same transaction.
        for d in dishes:
            data = d.model_dump(exclude={"allergens"})
            existing = db.get(Dish, d.id)
            if existing is None:
                db.add(Dish(**data))
            else:
                for k, v in data.items():
                    setattr(existing, k, v)
        db.flush()

        db.execute(delete(DishAllergen))
        db.flush()
        db.add_all(
            DishAllergen(dish_id=d.id, allergen_code=code)
            for d in dishes
            for code in sorted(set(d.allergens))
        )
        db.commit()

        # Post-seed integrity assertions
        rest_count = db.scalar(select(func.count(Restaurant.id))) or 0
        dish_count = db.scalar(select(func.count(Dish.id))) or 0
        link_count = db.scalar(select(func.count(DishAllergen.dish_id))) or 0
        closed_count = db.scalar(
            select(func.count(Restaurant.id)).where(Restaurant.is_open.is_(False))
        ) or 0
        counts_per_rest = Counter(db.scalars(select(Dish.restaurant_id)).all())

        assert rest_count == len(restaurants) == 120, f"Expected 120 restaurants, got {rest_count}"
        assert dish_count == len(dishes) == 3000, f"Expected 3000 dishes, got {dish_count}"
        assert set(counts_per_rest.values()) == {25}, f"Unexpected dishes/restaurant: {set(counts_per_rest.values())}"
        assert link_count == expected_allergen_links, f"Expected {expected_allergen_links} allergen links, got {link_count}"
        assert closed_count == 9, f"Expected 9 closed restaurants, got {closed_count}"
        assert db.get(Restaurant, "R001") is not None, "Missing R001"
        assert db.get(Dish, "D0001") is not None, "Missing D0001"

    return {
        "restaurants": rest_count,
        "dishes": dish_count,
        "allergens": len(all_allergens),
        "dish_allergen_links": link_count,
        "closed_restaurants": closed_count,
    }


if __name__ == "__main__":
    summary = seed_database()
    print(f"Seeded successfully: {json.dumps(summary)}")
