"""Request and response models.

These are the API's contract: FastAPI validates every request against
them and generates the /docs page from them.
"""

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

# ---------- Auth ----------


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105  the OAuth token type, not a secret
    expires_in: int


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    created_at: datetime


# ---------- Geometry ----------


class GeoJSONPolygon(BaseModel):
    """A GeoJSON polygon: rings of [longitude, latitude] points."""

    type: Literal["Polygon"]
    coordinates: list[list[list[float]]] = Field(min_length=1, max_length=1)

    @field_validator("coordinates")
    @classmethod
    def check_ring(cls, rings: list[list[list[float]]]) -> list[list[list[float]]]:
        ring = rings[0]
        if len(ring) < 4:
            raise ValueError("A polygon ring needs at least 4 points (the first repeated at the end).")
        for point in ring:
            if len(point) != 2:
                raise ValueError("Each point must be [longitude, latitude].")
            lon, lat = point
            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                raise ValueError("Longitude must be -180..180 and latitude -90..90.")
        if ring[0] != ring[-1]:
            raise ValueError("The polygon ring must end at its first point.")
        return rings


# ---------- Listings ----------


class SortOrder(StrEnum):
    price_asc = "price_asc"
    price_desc = "price_desc"
    newest = "newest"


class ListingFilters(BaseModel):
    min_price: int | None = Field(default=None, ge=0)
    max_price: int | None = Field(default=None, ge=0)
    min_beds: int | None = Field(default=None, ge=0, le=20)
    min_baths: float | None = Field(default=None, ge=0, le=20)
    min_sqft: int | None = Field(default=None, ge=0)


class SearchRequest(BaseModel):
    area: GeoJSONPolygon
    filters: ListingFilters = ListingFilters()
    sort: SortOrder = SortOrder.price_asc
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=50)


class ListingOut(BaseModel):
    id: int
    address: str
    city: str
    neighborhood: str
    latitude: float
    longitude: float
    price: int
    beds: int
    baths: float
    sqft: int
    year_built: int
    est_rent: int
    price_per_sqft: float
    listed_at: datetime


class SearchResponse(BaseModel):
    items: list[ListingOut]
    total: int
    page: int
    page_size: int


class CompSale(BaseModel):
    id: int
    address: str
    price: int
    sqft: int
    beds: int
    price_per_sqft: float
    sold_on: str
    distance_m: float


class CompsResponse(BaseModel):
    listing_id: int
    radius_m: int
    months: int
    comps: list[CompSale]
    listing_price_per_sqft: float
    median_price_per_sqft: float | None
    difference_pct: float | None
    label: str


# ---------- Saved searches ----------


class SavedSearchCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    area: GeoJSONPolygon
    filters: ListingFilters = ListingFilters()


class SavedSearchOut(BaseModel):
    id: int
    name: str
    area: GeoJSONPolygon
    filters: ListingFilters
    created_at: datetime
    last_checked_at: datetime


# ---------- Deal Scout (AI agent) ----------


class DealPick(BaseModel):
    listing_id: int
    rank: int
    score: int = Field(ge=0, le=100)
    headline: str
    reasons: list[str]
    risks: list[str]
    address: str
    price: int


class DealMemoOut(BaseModel):
    id: int
    saved_search_id: int
    created_at: datetime
    trigger: str
    status: str
    model: str
    summary: str
    picks: list[DealPick]
    steps: int
    input_tokens: int
    output_tokens: int


class DealScoutQueued(BaseModel):
    status: str = "queued"
    message: str
