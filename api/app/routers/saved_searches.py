from datetime import timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agents.deal_scout import format_memo_email, run_deal_scout, tokens_used_today
from app.agents.llm import get_llm_client
from app.config import get_settings
from app.db import SessionLocal, get_db
from app.deps import get_current_user
from app.emailer import get_email_sender
from app.models import DealMemo, SavedSearch, User
from app.schemas import DealMemoOut, DealScoutQueued, SavedSearchCreate, SavedSearchOut
from app.services.saved_searches import (
    SavedSearchLimitError,
    create_saved_search,
    delete_saved_search,
    list_saved_searches,
)
from app.services.search import InvalidAreaError

# Every route here requires sign-in, and only ever touches the caller's own searches.
router = APIRouter(prefix="/saved-searches", tags=["saved searches"])


@router.get("", response_model=list[SavedSearchOut])
def list_mine(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[SavedSearchOut]:
    return list_saved_searches(db, user.id)


@router.post("", response_model=SavedSearchOut, status_code=status.HTTP_201_CREATED)
def create(
    body: SavedSearchCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> SavedSearchOut:
    try:
        return create_saved_search(db, user.id, body)
    except InvalidAreaError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e)) from None
    except SavedSearchLimitError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, str(e)) from None


@router.delete("/{saved_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete(saved_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Response:
    # 404 (not 403) for someone else's search, so ids of other users' searches aren't confirmed.
    if not delete_saved_search(db, user.id, saved_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Saved search not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- Deal Scout (AI agent) ----------


def _owned_search(db: Session, user: User, saved_id: int) -> SavedSearch:
    saved = db.scalar(select(SavedSearch).where(SavedSearch.id == saved_id, SavedSearch.user_id == user.id))
    if saved is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Saved search not found.")
    return saved


@router.get("/{saved_id}/deal-memos", response_model=list[DealMemoOut])
def list_deal_memos(
    saved_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[DealMemo]:
    """The latest Deal Scout memos for one of your saved searches, newest first."""
    _owned_search(db, user, saved_id)
    return list(
        db.scalars(
            select(DealMemo)
            .where(DealMemo.saved_search_id == saved_id)
            .order_by(DealMemo.created_at.desc(), DealMemo.id.desc())
            .limit(10)
        )
    )


def _run_in_background(saved_id: int) -> None:
    # Runs after the response is sent, with its own database session (the request's is closed by then).
    settings = get_settings()
    with SessionLocal() as db:
        saved = db.get(SavedSearch, saved_id)
        if saved is None:
            return
        result = run_deal_scout(db, saved, get_llm_client(settings), settings, trigger="manual")
        if result.memo.status == "completed":
            get_email_sender().send(format_memo_email(saved, result.memo))


@router.post("/{saved_id}/deal-scout", response_model=DealScoutQueued, status_code=status.HTTP_202_ACCEPTED)
def start_deal_scout(
    saved_id: int,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DealScoutQueued:
    """Start a Deal Scout run now. It takes up to a minute; the memo then appears in deal-memos."""
    settings = get_settings()
    _owned_search(db, user, saved_id)
    runs_today = db.scalar(
        select(func.count())
        .select_from(DealMemo)
        .where(
            DealMemo.user_id == user.id,
            DealMemo.trigger == "manual",
            DealMemo.created_at > func.now() - timedelta(days=1),
        )
    )
    if runs_today >= settings.agent_manual_runs_per_user_per_day:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Deal Scout can run {settings.agent_manual_runs_per_user_per_day} times a day per account. "
            "Try again tomorrow.",
        )
    if tokens_used_today(db) >= settings.agent_daily_token_budget:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "Deal Scout has used today's AI budget. Try again tomorrow."
        )
    background.add_task(_run_in_background, saved_id)
    return DealScoutQueued(message="Deal Scout is working. Its memo appears here in about a minute.")
