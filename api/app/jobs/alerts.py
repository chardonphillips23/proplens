"""Saved-search alert job.

For each saved search, find listings that appeared since it was last
checked, inside its area and matching its filters, that haven't already
been sent. Email the owner one summary, record what was sent, and move
the "last checked" time forward.

Run once:     python -m app.jobs.alerts
Run forever:  python -m app.jobs.alerts --loop --interval 300
"""

import argparse
import logging
import time
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.emailer import Email, EmailSender, get_email_sender
from app.models import Alert, Listing, SavedSearch, User
from app.schemas import ListingFilters
from app.services.search import apply_filters

log = logging.getLogger("proplens.alerts")


def new_matches(db: Session, saved: SavedSearch) -> list[Listing]:
    already_sent = select(Alert.listing_id).where(Alert.saved_search_id == saved.id)
    stmt = select(Listing).where(
        func.ST_Within(Listing.location, saved.area),
        Listing.listed_at > saved.last_checked_at,
        Listing.id.not_in(already_sent),
    )
    stmt = apply_filters(stmt, ListingFilters.model_validate(saved.filters or {}))
    return list(db.scalars(stmt.order_by(Listing.listed_at.asc())))


def format_email(owner: User, saved: SavedSearch, listings: list[Listing]) -> Email:
    lines = [f'{len(listings)} new home(s) match your saved search "{saved.name}":', ""]
    for listing in listings:
        lines.append(
            f"- {listing.address}, {listing.neighborhood}: ${listing.price:,} · "
            f"{listing.beds} bd · {float(listing.baths):g} ba · {listing.sqft:,} sq ft"
        )
    return Email(to=owner.email, subject=f'New homes for "{saved.name}"', body="\n".join(lines))


def run_once(db: Session, sender: EmailSender, now: datetime | None = None) -> int:
    """Process every saved search once. Returns the number of alerts sent."""
    sent = 0
    for saved in db.scalars(select(SavedSearch).order_by(SavedSearch.id)):
        checked_at = now or db.scalar(select(func.now()))
        matches = new_matches(db, saved)
        if matches:
            sender.send(format_email(saved.user, saved, matches))
            db.add_all(Alert(saved_search_id=saved.id, listing_id=m.id) for m in matches)
            sent += len(matches)
        saved.last_checked_at = checked_at
        # Commit per search: one failing search doesn't undo the others.
        db.commit()
    return sent


def main() -> None:
    parser = argparse.ArgumentParser(description="Send saved-search alerts.")
    parser.add_argument("--loop", action="store_true", help="Keep running on an interval.")
    parser.add_argument("--interval", type=int, default=300, help="Seconds between runs when looping.")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

    sender = get_email_sender()
    while True:
        try:
            with SessionLocal() as db:
                count = run_once(db, sender)
            log.info("alert run finished: %d alert(s) sent", count)
        except Exception:
            # Log and keep going: one bad run shouldn't stop future alerts.
            log.exception("alert run failed")
        if not args.loop:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
