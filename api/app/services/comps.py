"""Comparable sales ("comps"): is a listing priced above or below its neighbors?

Method: recent sales within a set distance and of similar size, compared
by price per square foot. Price per square foot is used rather than total
price so a 1,600 sq ft home and a 1,900 sq ft home can be compared fairly.
"""

from datetime import date, timedelta
from statistics import median

from geoalchemy2 import Geography
from sqlalchemy import cast, func, select
from sqlalchemy.orm import Session

from app.models import Listing, Sale
from app.schemas import CompSale, CompsResponse

MIN_COMPS = 3  # Fewer than this and the comparison isn't meaningful.
SIZE_TOLERANCE = 0.25  # Comps must be within ±25% of the listing's size.
IN_LINE_BAND_PCT = 2.0  # Within ±2% counts as "in line".


def comparison_label(difference_pct: float | None, comp_count: int) -> str:
    """Plain-English verdict shown on listing cards."""
    if difference_pct is None or comp_count < MIN_COMPS:
        return "Not enough nearby sales to compare"
    if abs(difference_pct) <= IN_LINE_BAND_PCT:
        return "In line with nearby sales"
    direction = "below" if difference_pct < 0 else "above"
    return f"{abs(difference_pct):.0f}% {direction} nearby sales"


def compare_price_per_sqft(listing_ppsf: float, comp_ppsfs: list[float]) -> tuple[float | None, float | None]:
    """Return (median comp price per sq ft, % difference of the listing from it).

    The median is used instead of the average so one unusual sale
    (a teardown or a luxury flip) doesn't skew the result.
    """
    if len(comp_ppsfs) < MIN_COMPS:
        return None, None
    med = median(comp_ppsfs)
    return round(med, 2), round((listing_ppsf - med) / med * 100, 1)


def get_comps(db: Session, listing_id: int, radius_m: int, months: int, limit: int = 10) -> CompsResponse | None:
    listing = db.get(Listing, listing_id)
    if listing is None:
        return None

    since = date.today() - timedelta(days=round(months * 30.44))
    # Read the listing's point inside the query, so it never round-trips through Python.
    # Casting to geography makes distances come back in meters.
    here = cast(select(Listing.location).where(Listing.id == listing.id).scalar_subquery(), Geography)
    there = cast(Sale.location, Geography)
    distance = func.ST_Distance(there, here)
    rows = db.execute(
        select(Sale, distance.label("distance_m"))
        .where(
            func.ST_DWithin(there, here, radius_m),
            Sale.sold_on >= since,
            Sale.sqft.between(listing.sqft * (1 - SIZE_TOLERANCE), listing.sqft * (1 + SIZE_TOLERANCE)),
        )
        .order_by(distance)
        .limit(limit)
    ).all()

    comps = [
        CompSale(
            id=s.id,
            address=s.address,
            price=s.price,
            sqft=s.sqft,
            beds=s.beds,
            price_per_sqft=round(s.price / s.sqft, 2),
            sold_on=s.sold_on.isoformat(),
            distance_m=round(d, 1),
        )
        for s, d in rows
    ]
    listing_ppsf = round(listing.price / listing.sqft, 2)
    med, diff = compare_price_per_sqft(listing_ppsf, [c.price_per_sqft for c in comps])

    return CompsResponse(
        listing_id=listing.id,
        radius_m=radius_m,
        months=months,
        comps=comps,
        listing_price_per_sqft=listing_ppsf,
        median_price_per_sqft=med,
        difference_pct=diff,
        label=comparison_label(diff, len(comps)),
    )
