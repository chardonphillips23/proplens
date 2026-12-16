from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app.emailer import ConsoleEmailSender
from app.jobs.alerts import run_once
from app.models import Alert
from tests.conftest import CENTER_LAT, CENTER_LON, add_listing, auth_header, register, square


def save_search(client, filters=None):
    headers = auth_header(register(client, email="buyer@example.com"))
    body = {"name": "Downtown", "area": square(CENTER_LON, CENTER_LAT), "filters": filters or {}}
    assert client.post("/saved-searches", json=body, headers=headers).status_code == 201


def test_emails_new_matching_listing_once(client, db):
    add_listing(db, address="Old listing", listed_at=datetime.now(UTC) - timedelta(days=10))
    save_search(client, filters={"min_beds": 3})
    add_listing(db, address="New match", beds=3, listed_at=datetime.now(UTC) + timedelta(seconds=1))
    add_listing(db, address="New but too small", beds=1, listed_at=datetime.now(UTC) + timedelta(seconds=1))
    soon = datetime.now(UTC) + timedelta(seconds=1)
    add_listing(db, address="New but elsewhere", lon=CENTER_LON + 0.3, listed_at=soon)

    sender = ConsoleEmailSender()
    assert run_once(db, sender, now=datetime.now(UTC) + timedelta(minutes=1)) == 1
    assert len(sender.sent) == 1
    assert sender.sent[0].to == "buyer@example.com"
    assert "New match" in sender.sent[0].body
    assert "Old listing" not in sender.sent[0].body

    # Second run: nothing new, nothing sent again.
    assert run_once(db, sender, now=datetime.now(UTC) + timedelta(minutes=2)) == 0
    assert len(sender.sent) == 1
    assert db.scalar(select(func.count()).select_from(Alert)) == 1


def test_no_email_when_nothing_matches(client, db):
    save_search(client)
    sender = ConsoleEmailSender()
    assert run_once(db, sender) == 0
    assert sender.sent == []
