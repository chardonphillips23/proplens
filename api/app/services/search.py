"""Find listings inside a drawn area, with filters, sorting and pages."""

import json

from geoalchemy2 import Geography
from sqlalchemy import Select, cast, func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Listing
from app.schemas import GeoJSONPolygon, ListingFilters, ListingOut, SearchRequest, SearchResponse, SortOrder


class InvalidAreaError(ValueError):
    """The drawn area can't be searched (self-crossing, too big, too detailed)."""


def polygon_expr(area: GeoJSONPolygon):
    """Turn a GeoJSON polygon into a PostGIS geometry expression (SRID 4326).

    The JSON is passed as a bound parameter, never pasted into SQL text.
    """
    return func.ST_SetSRID(func.ST_GeomFromGeoJSON(json.dumps(area.model_dump())), 4326)


def validate_area(db: Session, area: GeoJSONPolygon) -> None:
    settings = get_settings()
    if len(area.coordinates[0]) > settings.max_polygon_points:
        raise InvalidAreaError(f"The area has too many points (max {settings.max_polygon_points}).")

    geom = polygon_expr(area)
    is_valid, area_km2 = db.execute(
        select(func.ST_IsValid(geom), func.ST_Area(cast(geom, Geography)) / 1_000_000)
    ).one()
    if not is_valid:
        raise InvalidAreaError("The area's outline crosses itself. Redraw it as a simple shape.")
    if area_km2 > settings.max_search_area_km2:
        raise InvalidAreaError(
            f"The area is too large ({area_km2:,.0f} km²). Zoom in and draw a smaller area "
            f"(max {settings.max_search_area_km2:,.0f} km²)."
        )


def apply_filters(stmt: Select, filters: ListingFilters) -> Select:
    if filters.min_price is not None:
        stmt = stmt.where(Listing.price >= filters.min_price)
    if filters.max_price is not None:
        stmt = stmt.where(Listing.price <= filters.max_price)
    if filters.min_beds is not None:
        stmt = stmt.where(Listing.beds >= filters.min_beds)
    if filters.min_baths is not None:
        stmt = stmt.where(Listing.baths >= filters.min_baths)
    if filters.min_sqft is not None:
        stmt = stmt.where(Listing.sqft >= filters.min_sqft)
    return stmt


_ORDER = {
    SortOrder.price_asc: (Listing.price.asc(), Listing.id.asc()),
    SortOrder.price_desc: (Listing.price.desc(), Listing.id.asc()),
    SortOrder.newest: (Listing.listed_at.desc(), Listing.id.asc()),
}

# Columns every listing response needs, including coordinates pulled out of the geometry.
_LISTING_COLUMNS = (Listing, func.ST_Y(Listing.location).label("lat"), func.ST_X(Listing.location).label("lon"))


def to_listing_out(listing: Listing, lat: float, lon: float) -> ListingOut:
    return ListingOut(
        id=listing.id,
        address=listing.address,
        city=listing.city,
        neighborhood=listing.neighborhood,
        latitude=lat,
        longitude=lon,
        price=listing.price,
        beds=listing.beds,
        baths=float(listing.baths),
        sqft=listing.sqft,
        year_built=listing.year_built,
        est_rent=listing.est_rent,
        price_per_sqft=round(listing.price / listing.sqft, 2),
        listed_at=listing.listed_at,
    )


def search_listings(db: Session, req: SearchRequest) -> SearchResponse:
    validate_area(db, req.area)

    base = select(*_LISTING_COLUMNS).where(func.ST_Within(Listing.location, polygon_expr(req.area)))
    base = apply_filters(base, req.filters)

    total = db.scalar(select(func.count()).select_from(base.subquery()))
    rows = db.execute(
        base.order_by(*_ORDER[req.sort]).offset((req.page - 1) * req.page_size).limit(req.page_size)
    ).all()

    return SearchResponse(
        items=[to_listing_out(row.Listing, row.lat, row.lon) for row in rows],
        total=total or 0,
        page=req.page,
        page_size=req.page_size,
    )


def get_listing(db: Session, listing_id: int) -> ListingOut | None:
    row = db.execute(select(*_LISTING_COLUMNS).where(Listing.id == listing_id)).one_or_none()
    return to_listing_out(row.Listing, row.lat, row.lon) if row else None
