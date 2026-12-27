from __future__ import annotations

import os
from typing import Any

import httpx

BACKEND_BASE_URL = os.getenv("BACKEND_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


def _normalize_allergen_arg(exclude_allergens: list[str] | str | None) -> str | None:
    if not exclude_allergens:
        return None
    items = [exclude_allergens] if isinstance(exclude_allergens, str) else list(exclude_allergens)
    cleaned = sorted({tok.strip().lower() for item in items if item for tok in str(item).split(",") if tok.strip()})
    return ",".join(cleaned) if cleaned else None


class CommerceClient:
    """Thin async HTTP client calling the authoritative FastAPI commerce backend."""

    def __init__(self, base_url: str = BACKEND_BASE_URL, timeout: float = 15.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
    ) -> Any:
        clean_params = {k: v for k, v in (params or {}).items() if v is not None}
        async with httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout) as client:
            resp = await client.request(method, path, params=clean_params, json=json)
            if resp.status_code >= 400:
                detail = f"HTTP {resp.status_code}"
                try:
                    body = resp.json()
                    if isinstance(body, dict) and "detail" in body:
                        detail = str(body["detail"])
                except Exception:
                    detail = resp.text or detail
                return {"error": True, "status_code": resp.status_code, "message": detail}
            return resp.json()

    async def search_restaurants(
        self,
        *,
        city: str | None = None,
        cuisine: str | None = None,
        query: str | None = None,
        only_open: bool = False,
        max_price_band: int | None = None,
        limit: int = 20,
    ) -> Any:
        return await self._request(
            "GET",
            "/api/restaurants",
            params={
                "city": city,
                "cuisine": cuisine,
                "query": query,
                "only_open": only_open,
                "max_price_band": max_price_band,
                "limit": limit,
            },
        )

    async def get_menu(
        self,
        restaurant_id: str,
        *,
        diet: str | None = None,
        exclude_allergens: list[str] | None = None,
        max_price: int | None = None,
        min_spice: int | None = None,
    ) -> Any:
        return await self._request(
            "GET",
            f"/api/restaurants/{restaurant_id}/menu",
            params={
                "diet": diet,
                "exclude_allergens": _normalize_allergen_arg(exclude_allergens),
                "max_price": max_price,
                "min_spice": min_spice,
            },
        )

    async def search_dishes(
        self,
        *,
        city: str | None = None,
        cuisine: str | None = None,
        restaurant_id: str | None = None,
        query: str | None = None,
        diet: str | None = None,
        exclude_allergens: list[str] | None = None,
        min_spice: int | None = None,
        max_spice: int | None = None,
        max_price: int | None = None,
        max_eta_minutes: int | None = None,
        only_open: bool = True,
        limit: int = 12,
    ) -> Any:
        return await self._request(
            "GET",
            "/api/dishes/search",
            params={
                "city": city,
                "cuisine": cuisine,
                "restaurant_id": restaurant_id,
                "query": query,
                "diet": diet,
                "exclude_allergens": _normalize_allergen_arg(exclude_allergens),
                "min_spice": min_spice,
                "max_spice": max_spice,
                "max_price": max_price,
                "max_eta_minutes": max_eta_minutes,
                "only_open": only_open,
                "limit": limit,
            },
        )

    async def get_dish(self, dish_id: str, user_lat: float | None = None, user_lng: float | None = None) -> Any:
        return await self._request(
            "GET",
            f"/api/dishes/{dish_id}",
            params={"user_lat": user_lat, "user_lng": user_lng},
        )

    async def get_cart(self, user_id: str) -> Any:
        return await self._request("GET", f"/api/cart/{user_id}")

    async def add_to_cart(self, user_id: str, dish_id: str, quantity: int = 1) -> Any:
        return await self._request(
            "POST",
            f"/api/cart/{user_id}/items",
            json={"dish_id": dish_id, "quantity": quantity},
        )

    async def update_cart_item(self, user_id: str, item_id: int, quantity: int) -> Any:
        return await self._request(
            "PATCH",
            f"/api/cart/{user_id}/items/{item_id}",
            json={"quantity": quantity},
        )

    async def clear_cart(self, user_id: str) -> Any:
        return await self._request("DELETE", f"/api/cart/{user_id}")

    async def quote_order(
        self,
        user_id: str,
        delivery_address: str | None = None,
        lat: float | None = None,
        lng: float | None = None,
    ) -> Any:
        return await self._request(
            "POST",
            "/api/orders/quote",
            json={
                "user_id": user_id,
                "delivery_address": delivery_address,
                "lat": lat,
                "lng": lng,
            },
        )

    async def place_order(
        self, user_id: str, confirmation_token: str, idempotency_key: str
    ) -> Any:
        return await self._request(
            "POST",
            "/api/orders",
            json={
                "user_id": user_id,
                "confirmation_token": confirmation_token,
                "idempotency_key": idempotency_key,
            },
        )
