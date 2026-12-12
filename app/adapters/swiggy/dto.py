"""Provider-neutral data transfer objects for Swiggy operations."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field


class SwiggyDTO(BaseModel):
    """Strict, immutable base for adapter DTOs."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class Address(SwiggyDTO):
    id: str
    label: str
    line1: str
    line2: str | None = None
    # Live Swiggy addresses carry no city/pincode/coordinates (only a free-text
    # line), so these are optional rather than fabricated. Mock fixtures still
    # populate them for display.
    city: str = ""
    pincode: str = ""
    latitude: float | None = None
    longitude: float | None = None
    is_default: bool = False

    @computed_field
    @property
    def display_line(self) -> str:
        parts = [self.line1, self.line2, self.city, self.pincode]
        return ", ".join(part for part in parts if part)


class RestaurantSummary(SwiggyDTO):
    id: str
    name: str
    cuisines: list[str] = Field(default_factory=list)
    area: str
    city: str
    rating: float | None = Field(default=None, ge=0, le=5)
    cost_for_two_paise: int = Field(ge=0)
    veg_only: bool = False
    delivery_time_min: int | None = Field(default=None, ge=0)
    image_url: str | None = None


class MenuItem(SwiggyDTO):
    id: str
    restaurant_id: str
    name: str
    description: str | None = None
    category: str
    price_paise: int = Field(ge=0)
    veg: bool
    available: bool = True
    tags: list[str] = Field(default_factory=list)


class MenuSection(SwiggyDTO):
    name: str
    items: list[MenuItem] = Field(default_factory=list)


class RestaurantMenu(SwiggyDTO):
    restaurant: RestaurantSummary
    sections: list[MenuSection] = Field(default_factory=list)

    @computed_field
    @property
    def item_count(self) -> int:
        return sum(len(section.items) for section in self.sections)


class CartItemInput(SwiggyDTO):
    menu_item_id: str
    quantity: int = Field(ge=1, le=20)


class CartLine(SwiggyDTO):
    menu_item_id: str
    name: str
    quantity: int = Field(ge=1)
    unit_price_paise: int = Field(ge=0)

    @computed_field
    @property
    def line_total_paise(self) -> int:
        return self.quantity * self.unit_price_paise


class Cart(SwiggyDTO):
    id: str
    restaurant_id: str | None = None
    restaurant_name: str | None = None
    lines: list[CartLine] = Field(default_factory=list)
    item_total_paise: int = Field(default=0, ge=0)
    delivery_fee_paise: int = Field(default=0, ge=0)
    taxes_paise: int = Field(default=0, ge=0)
    total_paise: int = Field(default=0, ge=0)
    payment_method: Literal["COD"] = "COD"
    updated_at: datetime

    @computed_field
    @property
    def is_empty(self) -> bool:
        return not self.lines


class Order(SwiggyDTO):
    id: str
    cart_id: str
    restaurant_name: str
    status: str
    total_paise: int = Field(ge=0)
    eta_minutes: int = Field(ge=0)
    payment_method: Literal["COD"] = "COD"
    placed_at: datetime


class OrderTrackingStep(SwiggyDTO):
    label: str
    state: Literal["done", "current", "pending"]


class OrderTracking(SwiggyDTO):
    order_id: str
    status: str
    steps: list[OrderTrackingStep] = Field(default_factory=list)
    updated_at: datetime
