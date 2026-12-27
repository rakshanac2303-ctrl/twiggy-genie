from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

DietType = Literal["veg", "jain", "egg", "nonveg"]
VegType = Literal["veg", "egg", "nonveg"]


class RestaurantOut(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    # Explicitly labelled so downstream LLM/MCP clients treat it as untrusted data.
    untrusted_description: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    eta_minutes: int | None = None
    distance_km: float | None = None


class DishOut(BaseModel):
    id: str
    restaurant_id: str
    restaurant_name: str | None = None
    city: str | None = None
    cuisine: str | None = None
    restaurant_is_open: bool | None = None
    name: str
    veg_type: VegType
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float
    eta_minutes: int | None = None
    distance_km: float | None = None


class MenuOut(BaseModel):
    restaurant: RestaurantOut
    dishes: list[DishOut]


class ProfileIn(BaseModel):
    diet: DietType = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    delivery_address: str = ""
    lat: float | None = None
    lng: float | None = None
    budget: int | None = Field(default=None, ge=1)


class ProfileOut(ProfileIn):
    id: str
    updated_at: datetime


class CartItemAddIn(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=50)
    allow_allergen_override: bool = False


class CartItemUpdateIn(BaseModel):
    quantity: int = Field(ge=0, le=50)


class CartItemOut(BaseModel):
    id: int
    dish_id: str
    dish_name: str
    veg_type: VegType
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    unit_price: int
    quantity: int
    line_total: int
    prep_minutes: int


class CartOut(BaseModel):
    user_id: str
    restaurant_id: str | None
    restaurant_name: str | None
    restaurant_city: str | None
    restaurant_is_open: bool | None
    items: list[CartItemOut]
    subtotal_inr: int
    total_inr: int
    item_count: int
    eta_minutes: int | None
    high_value_threshold: int
    requires_high_value_reconfirm: bool


class QuoteIn(BaseModel):
    user_id: str
    delivery_address: str | None = None
    lat: float | None = None
    lng: float | None = None


class QuoteOut(BaseModel):
    confirmation_token: str
    user_id: str
    restaurant_id: str
    restaurant_name: str
    delivery_address: str
    subtotal_inr: int
    total_inr: int
    eta_minutes: int
    distance_km: float
    items: list[CartItemOut]
    warnings: list[str]
    requires_confirmation: bool = True
    requires_high_value_reconfirm: bool
    high_value_threshold: int
    expires_at: datetime


class ConfirmTokenIn(BaseModel):
    user_id: str
    confirmation_token: str
    high_value_confirmed: bool = False


class ConfirmTokenOut(BaseModel):
    confirmation_token: str
    user_confirmed: bool
    high_value_confirmed: bool
    requires_high_value_reconfirm: bool
    ready_to_place: bool


class OrderPlaceIn(BaseModel):
    user_id: str
    confirmation_token: str
    idempotency_key: str = Field(min_length=4, max_length=128)


class OrderItemOut(BaseModel):
    dish_id: str
    dish_name: str
    unit_price: int
    quantity: int
    line_total: int


class OrderOut(BaseModel):
    id: str
    user_id: str
    restaurant_id: str
    restaurant_name: str
    idempotency_key: str
    subtotal_inr: int
    total_inr: int
    eta_minutes: int
    delivery_address: str
    status: str
    high_value_reconfirmed: bool
    created_at: datetime
    items: list[OrderItemOut]


class ChatMessageIn(BaseModel):
    user_id: str = "demo-user"
    message: str = Field(min_length=1, max_length=2000)
    history: list[dict[str, str]] = Field(default_factory=list)


class ChatResponseOut(BaseModel):
    reply: str
    provider: str
    intent_flags: dict[str, Any] = Field(default_factory=dict)
    recommended_dishes: list[DishOut] = Field(default_factory=list)
    restaurants: list[RestaurantOut] = Field(default_factory=list)
    pending_quote: QuoteOut | None = None
    cart: CartOut | None = None
    tool_trace: list[dict[str, Any]] = Field(default_factory=list)
