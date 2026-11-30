from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class MarketplaceProfile(BaseModel):
    id: str = Field(min_length=1)
    marketplace_id: Literal["A1F83G8C2ARO7P", "ATVPDKIKX0DER"]
    currency: Literal["GBP", "USD"]
    name: str = Field(min_length=1)

    @field_validator("currency")
    @classmethod
    def currency_matches_marketplace(cls, value: str, info):
        marketplace = info.data.get("marketplace_id")
        expected = {"A1F83G8C2ARO7P": "GBP", "ATVPDKIKX0DER": "USD"}.get(marketplace)
        if expected and value != expected:
            raise ValueError("currency does not match marketplace")
        return value


class Provenance(BaseModel):
    source: Literal["csv", "amazon", "ads", "tavily", "calculated"]
    observed_at: datetime
    reference: str = ""


class Product(BaseModel):
    profile_id: str
    sku: str
    asin: str | None = None
    title: str
    provenance: Provenance
