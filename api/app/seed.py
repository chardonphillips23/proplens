"""Generate realistic SAMPLE listings and sales around Austin, Texas.

Nothing here is real listing data. Homes are placed on real map
coordinates, with prices driven by each neighborhood's typical price
per square foot, so search and comps behave believably. The random
seed is fixed, so everyone gets the same data.

Run:  python -m app.seed            (skips if data already exists)
      python -m app.seed --reset    (deletes listings and sales first)
"""

import argparse
import random
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models import Alert, Listing, Sale, User
from app.security import hash_password


@dataclass(frozen=True)
class Neighborhood:
    name: str
    lat: float
    lon: float
    price_per_sqft: int  # typical sale price per square foot (sample figure)


NEIGHBORHOODS = [
    Neighborhood("Downtown", 30.2672, -97.7431, 520),
    Neighborhood("East Austin", 30.2640, -97.7200, 430),
    Neighborhood("Hyde Park", 30.3050, -97.7290, 450),
    Neighborhood("Mueller", 30.2980, -97.7040, 410),
    Neighborhood("South Congress", 30.2470, -97.7500, 480),
    Neighborhood("Zilker", 30.2610, -97.7700, 560),
    Neighborhood("North Loop", 30.3170, -97.7200, 380),
    Neighborhood("Circle C", 30.1930, -97.8840, 290),
    Neighborhood("Round Rock", 30.5083, -97.6789, 230),
    Neighborhood("Pflugerville", 30.4394, -97.6200, 220),
]

STREETS = [
    "Maple Ct",
    "Birch Ln",
    "Cedar Row",
    "Willow Bend",
    "Oak Hollow Dr",
    "Pecan St",
    "Live Oak Way",
    "Bluebonnet Ln",
    "Riverside Dr",
    "Mesquite Trl",
    "Agave Path",
    "Limestone Cir",
    "Barton Ridge",
    "Juniper Ave",
    "Prairie Rose Dr",
    "Hillcrest Rd",
    "Sunset Vista",
    "Creekside Blvd",
]

SPREAD_DEG = 0.015  # about 1.5 km around each neighborhood center


def _point(rng: random.Random, hood: Neighborhood) -> str:
    lat = hood.lat + rng.uniform(-SPREAD_DEG, SPREAD_DEG)
    lon = hood.lon + rng.uniform(-SPREAD_DEG, SPREAD_DEG)
    return f"SRID=4326;POINT({lon:.6f} {lat:.6f})"


def _home(rng: random.Random) -> tuple[int, float, int]:
    beds = rng.choices([1, 2, 3, 4, 5], weights=[5, 20, 40, 27, 8])[0]
    baths = max(1.0, beds - rng.choice([0, 0.5, 1, 1.5]))
    sqft = int(rng.gauss(550 + beds * 420, 180))
    return beds, baths, max(600, sqft)


def make_listings(rng: random.Random, count: int) -> list[Listing]:
    now = datetime.now(UTC)
    listings = []
    for _ in range(count):
        hood = rng.choice(NEIGHBORHOODS)
        beds, baths, sqft = _home(rng)
        # Each listing sits somewhere between 15% below and 15% above its area's typical price.
        price = round(sqft * hood.price_per_sqft * rng.uniform(0.85, 1.15), -3)
        listings.append(
            Listing(
                address=f"{rng.randint(100, 9899)} {rng.choice(STREETS)}",
                city="Austin, TX",
                neighborhood=hood.name,
                location=_point(rng, hood),
                price=int(price),
                beds=beds,
                baths=baths,
                sqft=sqft,
                year_built=rng.randint(1925, 2024),
                est_rent=int(round(price * rng.uniform(0.0045, 0.0065), -1)),
                listed_at=now - timedelta(days=rng.randint(1, 90), hours=rng.randint(0, 23)),
            )
        )
    return listings


def make_sales(rng: random.Random, count: int) -> list[Sale]:
    today = date.today()
    sales = []
    for _ in range(count):
        hood = rng.choice(NEIGHBORHOODS)
        beds, _, sqft = _home(rng)
        price = round(sqft * hood.price_per_sqft * rng.uniform(0.9, 1.1), -3)
        sales.append(
            Sale(
                address=f"{rng.randint(100, 9899)} {rng.choice(STREETS)}",
                location=_point(rng, hood),
                price=int(price),
                sqft=sqft,
                beds=beds,
                sold_on=today - timedelta(days=rng.randint(5, 540)),
            )
        )
    return sales


def ensure_demo_user(db: Session) -> None:
    settings = get_settings()
    exists = db.scalar(select(User).where(User.email == settings.demo_email.lower()))
    if exists is None:
        db.add(User(email=settings.demo_email.lower(), password_hash=hash_password(settings.demo_password)))


def seed(db: Session, listings: int = 300, sales: int = 1200, reset: bool = False, seed_value: int = 42) -> str:
    if reset:
        db.execute(delete(Alert))
        db.execute(delete(Listing))
        db.execute(delete(Sale))
    elif db.scalar(select(func.count()).select_from(Listing)):
        ensure_demo_user(db)
        db.commit()
        return "Listings already exist; skipped. Use --reset to regenerate."

    rng = random.Random(seed_value)
    db.add_all(make_listings(rng, listings))
    db.add_all(make_sales(rng, sales))
    ensure_demo_user(db)
    db.commit()
    return f"Seeded {listings} listings and {sales} sales around Austin, TX."


def main() -> None:
    parser = argparse.ArgumentParser(description="Load sample PropLens data.")
    parser.add_argument("--reset", action="store_true", help="Delete existing listings and sales first.")
    parser.add_argument("--listings", type=int, default=300)
    parser.add_argument("--sales", type=int, default=1200)
    args = parser.parse_args()
    with SessionLocal() as db:
        print(seed(db, args.listings, args.sales, args.reset))


if __name__ == "__main__":
    main()
