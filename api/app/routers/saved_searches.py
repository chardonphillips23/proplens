from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas import SavedSearchCreate, SavedSearchOut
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
