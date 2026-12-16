"""Saved searches: a drawn area plus filters, owned by one user."""

import json

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import SavedSearch
from app.schemas import GeoJSONPolygon, ListingFilters, SavedSearchCreate, SavedSearchOut
from app.services.search import polygon_expr, validate_area

MAX_SAVED_SEARCHES_PER_USER = 20


class SavedSearchLimitError(ValueError):
    pass


def _to_out(saved: SavedSearch, area_geojson: str) -> SavedSearchOut:
    return SavedSearchOut(
        id=saved.id,
        name=saved.name,
        area=GeoJSONPolygon.model_validate(json.loads(area_geojson)),
        filters=ListingFilters.model_validate(saved.filters or {}),
        created_at=saved.created_at,
        last_checked_at=saved.last_checked_at,
    )


def list_saved_searches(db: Session, user_id: int) -> list[SavedSearchOut]:
    rows = db.execute(
        select(SavedSearch, func.ST_AsGeoJSON(SavedSearch.area).label("geojson"))
        .where(SavedSearch.user_id == user_id)
        .order_by(SavedSearch.created_at.desc(), SavedSearch.id.desc())
    ).all()
    return [_to_out(r.SavedSearch, r.geojson) for r in rows]


def create_saved_search(db: Session, user_id: int, data: SavedSearchCreate) -> SavedSearchOut:
    validate_area(db, data.area)
    count = db.scalar(select(func.count()).select_from(SavedSearch).where(SavedSearch.user_id == user_id))
    if count >= MAX_SAVED_SEARCHES_PER_USER:
        raise SavedSearchLimitError(f"You can save up to {MAX_SAVED_SEARCHES_PER_USER} searches.")

    saved = SavedSearch(
        user_id=user_id,
        name=data.name,
        area=polygon_expr(data.area),
        filters=data.filters.model_dump(exclude_none=True),
    )
    db.add(saved)
    db.commit()
    geojson = db.scalar(select(func.ST_AsGeoJSON(SavedSearch.area)).where(SavedSearch.id == saved.id))
    db.refresh(saved)
    return _to_out(saved, geojson)


def delete_saved_search(db: Session, user_id: int, saved_id: int) -> bool:
    """Delete only if this user owns it. Returns False if not found or not theirs."""
    saved = db.scalar(select(SavedSearch).where(SavedSearch.id == saved_id, SavedSearch.user_id == user_id))
    if saved is None:
        return False
    db.delete(saved)
    db.commit()
    return True
