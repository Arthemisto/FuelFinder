from datetime import datetime, timedelta, timezone
from hashlib import sha256
import secrets
from urllib.parse import urlsplit

from fastapi import HTTPException, Request, Response
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models.user_model import User, UserSession

COOKIE_NAME = "fuelfinder_session"
SESSION_SECONDS = 7 * 24 * 60 * 60


def require_trusted_origin(request: Request) -> None:
    frontend = urlsplit(settings.frontend_url)
    expected_origin = f"{frontend.scheme}://{frontend.netloc}"
    if request.headers.get("origin") != expected_origin:
        raise HTTPException(403, "Untrusted request origin.")


def utc_now() -> datetime:
    # Store UTC without tzinfo consistently across SQLite and Oracle.
    return datetime.now(timezone.utc).replace(tzinfo=None)


def token_hash(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def find_or_create_user(db: Session, identity: dict) -> User:
    subject = identity["sub"]
    email = identity["email"]
    name = identity.get("name") or email
    user = db.query(User).filter(User.google_sub == subject).first()
    if user is None:
        # Oracle treats empty strings as NULL, so required fields must already
        # be populated when flush emits the first INSERT.
        user = User(google_sub=subject, name=name, email=email)
        db.add(user)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            user = db.query(User).filter(User.google_sub == subject).first()
            if user is None:
                raise
    user.email = email
    user.name = name
    db.commit()
    db.refresh(user)
    return user


def end_session(db: Session, request: Request) -> None:
    token = request.cookies.get(COOKIE_NAME)
    if token:
        db.execute(delete(UserSession).where(UserSession.token_hash == token_hash(token)))
        db.commit()


def create_session(db: Session, user: User, request: Request, response: Response) -> None:
    end_session(db, request)
    db.execute(delete(UserSession).where(UserSession.expires_at <= utc_now()))
    token = secrets.token_urlsafe(32)
    db.add(UserSession(
        token_hash=token_hash(token),
        user_id=user.id,
        expires_at=utc_now() + timedelta(seconds=SESSION_SECONDS),
    ))
    db.commit()
    response.set_cookie(
        COOKIE_NAME, token, max_age=SESSION_SECONDS,
        httponly=True, secure=settings.secure_cookies,
        samesite="lax", path="/api",
    )


def get_session_user(db: Session, request: Request) -> User | None:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    session = db.get(UserSession, token_hash(token))
    if session is None or session.expires_at <= utc_now():
        return None
    return db.get(User, session.user_id)
