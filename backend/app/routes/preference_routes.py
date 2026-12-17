from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.preference_schema import PreferencesResponse
from app.services.auth_service import get_session_user, require_trusted_origin
from app.services.preference_service import get_preferences, save_preferences

router = APIRouter(prefix="/api/account/preferences", tags=["account"])


def require_user_id(request: Request, db: Session = Depends(get_db)) -> int:
    user = get_session_user(db, request)
    if user is None:
        raise HTTPException(401, "Sign in to save your preferences.")
    return user.id


@router.get("", response_model=PreferencesResponse)
def read_preferences(
    response: Response,
    user_id: int = Depends(require_user_id),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    return get_preferences(db, user_id)


@router.put("", response_model=PreferencesResponse, dependencies=[Depends(require_trusted_origin)])
def update_preferences(
    choices: PreferencesResponse,
    response: Response,
    user_id: int = Depends(require_user_id),
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    return save_preferences(db, user_id, choices)
