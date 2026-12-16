from sqlalchemy import func, select

from app.models import Listing, Sale, User
from app.seed import seed


def test_seed_creates_sample_data_and_demo_user_and_is_repeatable(db, client):
    assert "Seeded 40 listings" in seed(db, listings=40, sales=120)
    assert db.scalar(select(func.count()).select_from(Listing)) == 40
    assert db.scalar(select(func.count()).select_from(Sale)) == 120
    assert db.scalar(select(func.count()).select_from(User)) == 1

    # Running again doesn't duplicate anything.
    assert "skipped" in seed(db, listings=40, sales=120)
    assert db.scalar(select(func.count()).select_from(Listing)) == 40

    # The demo account can sign in.
    res = client.post("/auth/login", json={"email": "demo@proplens.dev", "password": "demo-password-123"})
    assert res.status_code == 200
