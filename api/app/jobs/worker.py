"""Background worker: one pass of every scheduled job.

On AWS, EventBridge Scheduler starts this every 15 minutes as a short ECS task.
Locally, docker compose runs it in a loop.

Run once:     python -m app.jobs.worker
Run forever:  python -m app.jobs.worker --loop --interval 300
"""

import argparse
import logging
import time

from app.agents.deal_scout import run_due
from app.agents.llm import get_llm_client
from app.config import get_settings
from app.db import SessionLocal
from app.emailer import get_email_sender
from app.jobs import alerts

log = logging.getLogger("proplens.worker")


def run_once() -> None:
    settings = get_settings()
    sender = get_email_sender()
    # Each job is isolated: one failing never stops the other.
    try:
        with SessionLocal() as db:
            log.info("alerts: %d sent", alerts.run_once(db, sender))
    except Exception:
        log.exception("alerts job failed")
    try:
        with SessionLocal() as db:
            log.info("deal scout: %d run(s)", run_due(db, get_llm_client(settings), sender, settings))
    except Exception:
        log.exception("deal scout job failed")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run PropLens background jobs.")
    parser.add_argument("--loop", action="store_true")
    parser.add_argument("--interval", type=int, default=300)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    while True:
        run_once()
        if not args.loop:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
