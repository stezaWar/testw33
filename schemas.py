from datetime import datetime
from pydantic import BaseModel, ConfigDict


class OfferOut(BaseModel):
    shop_name: str
    price: int
    url: str
    in_stock: bool
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ConditionerCatalogItem(BaseModel):
    id: int
    sku: str
    brand: str
    full_name: str
    btu: int | None
    area_sqm: int | None
    is_inverter: bool
    min_price: int
    best_shop: str
    offers_count: int


class ConditionerDetailOut(BaseModel):
    id: int
    sku: str
    brand: str
    full_name: str
    btu: int | None
    area_sqm: int | None
    is_inverter: bool
    offers: list[OfferOut]

    model_config = ConfigDict(from_attributes=True)