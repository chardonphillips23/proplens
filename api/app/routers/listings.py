from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import CompsResponse, ListingOut, SearchRequest, SearchResponse
from app.services.comps import get_comps
from app.services.search import InvalidAreaError, get_listing, search_listings

router = APIRouter(prefix="/listings", tags=["listings"])


@router.post("/search", response_model=SearchResponse)
def search(body: SearchRequest, db: Session = Depends(get_db)) -> SearchResponse:
    """Homes inside the drawn area that match the filters.

    POST rather than GET because the drawn polygon can be too long for a URL.
    Public: anyone can search without an account.
    """
    try:
        return search_listings(db, body)
    except InvalidAreaError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e)) from None


@router.get("/{listing_id}", response_model=ListingOut)
def listing_detail(listing_id: int, db: Session = Depends(get_db)) -> ListingOut:
    listing = get_listing(db, listing_id)
    if listing is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Listing not found.")
    return listing


@router.get("/{listing_id}/comps", response_model=CompsResponse)
def listing_comps(
    listing_id: int,
    radius_m: int = Query(default=1600, ge=200, le=8000, description="Search radius in meters (1600 m ≈ 1 mile)"),
    months: int = Query(default=12, ge=1, le=36, description="How far back to look for sales"),
    db: Session = Depends(get_db),
) -> CompsResponse:
    result = get_comps(db, listing_id, radius_m, months)
    if result is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Listing not found.")
    return result
