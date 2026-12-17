"""Auth tests use an isolated in-memory DB and never call Google."""
import asyncio
from datetime import timedelta
from unittest.mock import AsyncMock

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import get_db
from app.main import app
from app.models.user_model import User, UserSession
from app.routes.auth_routes import google
from app.services.auth_service import COOKIE_NAME, token_hash, utc_now


@pytest.fixture
def auth_db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    User.__table__.create(engine)
    UserSession.__table__.create(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override_db():
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    yield factory
    app.dependency_overrides.pop(get_db, None)
    engine.dispose()


def test_login_logout_and_isolation(auth_db, monkeypatch):
    if not settings.session_secret:
        pytest.skip("OAuth session middleware is not configured")
    monkeypatch.setattr(google, "authorize_access_token", AsyncMock(return_value={
        "userinfo": {"sub": "test-google-id", "email": "tester@example.com", "name": "Tester", "email_verified": True},
    }))

    async def scenario():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            assert (await client.get("/api/auth/me")).json() == {"user": None}
            result = await client.get("/api/auth/google/callback")
            assert result.status_code == 303
            cookie = result.headers["set-cookie"]
            assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "Path=/api" in cookie
            token = client.cookies.get(COOKIE_NAME)
            with auth_db() as db:
                assert db.get(UserSession, token_hash(token)) is not None
                assert db.get(UserSession, token) is None
            assert (await client.get("/api/auth/me")).json()["user"]["name"] == "Tester"
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as stranger:
                assert (await stranger.get("/api/auth/me")).json()["user"] is None
            assert (await client.post("/api/auth/logout", headers={"origin": "https://evil.example"})).status_code == 403
            assert (await client.get("/api/auth/me")).json()["user"] is not None
            assert (await client.post("/api/auth/logout", headers={"origin": settings.frontend_url.rstrip('/')})).status_code == 204
            client.cookies.set(COOKIE_NAME, token, domain="test.local", path="/api")
            assert (await client.get("/api/auth/me")).json()["user"] is None

    asyncio.run(scenario())


def test_expired_and_forged_sessions(auth_db):
    with auth_db() as db:
        user = User(google_sub="expired", name="Expired", email="expired@example.com")
        db.add(user)
        db.flush()
        db.add(UserSession(token_hash=token_hash("expired-token"), user_id=user.id, expires_at=utc_now() - timedelta(seconds=1)))
        db.commit()

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            for value in ("expired-token", "forged-token"):
                client.cookies.set(COOKIE_NAME, value, domain="test.local", path="/api")
                assert (await client.get("/api/auth/me")).json()["user"] is None

    asyncio.run(scenario())


def test_callback_rejects_missing_state(auth_db):
    if not settings.session_secret:
        pytest.skip("OAuth session middleware is not configured")

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            result = await client.get("/api/auth/google/callback?code=fake&state=forged")
            assert result.status_code == 303
            assert "auth_error=google" in result.headers["location"]
            assert (await client.get("/api/auth/me")).json()["user"] is None
        with auth_db() as db:
            assert db.query(User).count() == 0

    asyncio.run(scenario())


def test_unverified_identity_is_rejected(auth_db, monkeypatch):
    if not settings.session_secret:
        pytest.skip("OAuth session middleware is not configured")
    monkeypatch.setattr(google, "authorize_access_token", AsyncMock(return_value={
        "userinfo": {"sub": "bad", "email": "tester@example.com", "email_verified": False},
    }))

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            assert (await client.get("/api/auth/google/callback")).status_code == 400
        with auth_db() as db:
            assert db.query(User).count() == 0

    asyncio.run(scenario())
