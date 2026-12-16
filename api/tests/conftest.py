"""Test setup: a real PostGIS database, migrated with Alembic, emptied between tests.

Tests use a separate database (proplens_test) so they never touch your dev data.
Override with TEST_DATABASE_URL if your setup differs.
"""

import os
from datetime import UTC, date, datetime, timedelta

# Settings must be in place before the app (and its database engine) is imported.
TEST_DB_URL = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://proplens:proplens@localhost:5432/proplens_test")
os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ.setdefault("JWT_SECRET", "test-secret-value-at-least-16-chars")
os.environ.setdefault("LOGIN_RATE_LIMIT_PER_MINUTE", "5")
os.environ.setdefault("DEMO_PASSWORD", "demo-password-123")
os.environ["EMAIL_BACKEND"] = "console"
os.environ["AGENT_PROVIDER"] = "mock"  # tests never call a paid AI API

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Listing, Sale  # noqa: E402
from app.security import login_limiter  # noqa: E402

API_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# A fixed spot in Austin used by most tests.
CENTER_LON, CENTER_LAT = -97.7431, 30.2672


def _ensure_database_exists() -> None:
    url = make_url(TEST_DB_URL)
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": url.database})
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin.dispose()


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    _ensure_database_exists()
    cfg = Config(os.path.join(API_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(API_DIR, "alembic"))
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def clean_tables():
    with SessionLocal() as db:
        db.execute(text("TRUNCATE deal_memos, alerts, saved_searches, listings, sales, users RESTART IDENTITY CASCADE"))
        db.commit()
    login_limiter.reset()
    yield


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


# ---------- helpers ----------


def point(lon: float, lat: float) -> str:
    return f"SRID=4326;POINT({lon} {lat})"


def square(lon: float, lat: float, half_deg: float = 0.01) -> dict:
    """A GeoJSON square centered on a point (0.01° ≈ 1 km)."""
    return {
        "type": "Polygon",
        "coordinates": [
            [
                [lon - half_deg, lat - half_deg],
                [lon + half_deg, lat - half_deg],
                [lon + half_deg, lat + half_deg],
                [lon - half_deg, lat + half_deg],
                [lon - half_deg, lat - half_deg],
            ]
        ],
    }


def add_listing(
    db,
    lon=CENTER_LON,
    lat=CENTER_LAT,
    price=400_000,
    sqft=2000,
    beds=3,
    baths=2.0,
    listed_at=None,
    address="1 Test St",
    est_rent=2400,
) -> Listing:
    listing = Listing(
        address=address,
        city="Austin, TX",
        neighborhood="Downtown",
        location=point(lon, lat),
        price=price,
        beds=beds,
        baths=baths,
        sqft=sqft,
        year_built=2000,
        est_rent=est_rent,
        listed_at=listed_at or datetime.now(UTC) - timedelta(days=3),
    )
    db.add(listing)
    db.commit()
    return listing


def add_sale(db, lon=CENTER_LON, lat=CENTER_LAT, price=400_000, sqft=2000, beds=3, days_ago=30) -> Sale:
    sale = Sale(
        address="9 Sold Rd",
        location=point(lon, lat),
        price=price,
        sqft=sqft,
        beds=beds,
        sold_on=date.today() - timedelta(days=days_ago),
    )
    db.add(sale)
    db.commit()
    return sale


def register(client, email="cj@example.com", password="correct-horse-battery") -> str:
    res = client.post("/auth/register", json={"email": email, "password": password})
    assert res.status_code == 201, res.text
    return res.json()["access_token"]


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
