"""Auth tests use an isolated in-memory DB and never call Google."""
import asyncio
from datetime import timedelta
from unittest.mock import AsyncMock

import httpx
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import get_db
from app.main import app
from app.models.user_model import User, UserSession, UserPreferences
from app.routes.auth_routes import google
from app.services.auth_service import COOKIE_NAME, find_or_create_user, token_hash, utc_now


@pytest.fixture
def auth_db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    User.__table__.create(engine)
    UserSession.__table__.create(engine)
    UserPreferences.__table__.create(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override_db():
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    yield factory
    app.dependency_overrides.pop(get_db, None)
    engine.dispose()


@pytest.mark.parametrize("name", ["Tester", "", None])
def test_new_user_insert_has_nonempty_required_fields(auth_db, name):
    # SQLite accepts empty strings in NOT NULL columns; Oracle treats them as
    # NULL. Reject them at the DB boundary to catch an invalid first INSERT,
    # even if the application would fill the fields later.
    with auth_db() as db:
        db.execute(text("""
            CREATE TRIGGER reject_empty_user_fields BEFORE INSERT ON app_users
            WHEN NEW.name = '' OR NEW.email = ''
            BEGIN
                SELECT RAISE(ABORT, 'Oracle-style NOT NULL violation');
            END
        """))
        db.commit()
        identity = {"sub": "oracle-regression", "name": name, "email": "tester@example.com"}
        user = find_or_create_user(db, identity)
        assert user.name == (name or identity["email"])
        assert user.email == identity["email"]
        original_id = user.id
        identity.update(name="Updated profile", email="updated@example.com")
        updated = find_or_create_user(db, identity)
        assert updated.id == original_id
        assert updated.name == "Updated profile"
        assert updated.email == "updated@example.com"
        assert db.query(User).count() == 1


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
            assert result.headers['location'] == settings.frontend_url.rstrip('/') + '/search'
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
            assert result.headers['location'] == settings.frontend_url.rstrip('/') + '/search?auth_error=google'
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


def test_preferences_persist_and_are_private(auth_db):
    # Create real session records without depending on Google credentials.
    with auth_db() as db:
        first = User(google_sub="first", name="First", email="first@example.com")
        second = User(google_sub="second", name="Second", email="second@example.com")
        db.add_all([first, second])
        db.flush()
        for token, user in (("first-token", first), ("second-token", second)):
            db.add(UserSession(token_hash=token_hash(token), user_id=user.id, expires_at=utc_now() + timedelta(days=1)))
        db.commit()
        first_id = first.id

    async def scenario():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            client.cookies.set(COOKIE_NAME, "first-token", domain="test.local", path="/api")
            assert (await client.get("/api/account/preferences")).json() == {"fuel_type": "diesel", "radius_km": 5}
            headers = {"origin": settings.frontend_url.rstrip('/')}
            choices = {"fuel_type": "petrol95", "radius_km": 20}
            result = await client.put("/api/account/preferences", json=choices, headers=headers)
            assert result.status_code == 200
            assert result.headers["cache-control"] == "no-store"
            # A different browser/client with the same valid session restores the choices.
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as restored:
                restored.cookies.set(COOKIE_NAME, "first-token", domain="test.local", path="/api")
                assert (await restored.get("/api/account/preferences")).json() == choices
            client.cookies.set(COOKIE_NAME, "second-token", domain="test.local", path="/api")
            assert (await client.get("/api/account/preferences")).json() == {"fuel_type": "diesel", "radius_km": 5}
            assert (await client.put("/api/account/preferences", json={"fuel_type": "lpg", "radius_km": 50}, headers=headers)).status_code == 200
            client.cookies.set(COOKIE_NAME, "first-token", domain="test.local", path="/api")
            assert (await client.get("/api/account/preferences")).json() == choices
            assert (await client.post("/api/auth/logout", headers=headers)).status_code == 204
            assert (await client.get("/api/account/preferences")).status_code == 401
            # Preferences outlive the session and are available after a new login.
            with auth_db() as db:
                assert db.get(UserPreferences, first_id).radius_km == 20
                db.add(UserSession(token_hash=token_hash("new-session"), user_id=first_id, expires_at=utc_now() + timedelta(days=1)))
                db.commit()
            client.cookies.set(COOKIE_NAME, "new-session", domain="test.local", path="/api")
            assert (await client.get("/api/account/preferences")).json() == choices

    asyncio.run(scenario())


def test_preferences_require_valid_session_and_origin(auth_db):
    async def scenario():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            choices = {"fuel_type": "diesel", "radius_km": 10}
            assert (await client.get("/api/account/preferences")).status_code == 401
            assert (await client.put("/api/account/preferences", json=choices, headers={"origin": settings.frontend_url.rstrip('/')})).status_code == 401
            assert (await client.put("/api/account/preferences", json=choices, headers={"origin": "https://evil.example"})).status_code == 403
            assert (await client.put("/api/account/preferences", json=choices)).status_code == 403
            client.cookies.set(COOKIE_NAME, "forged-token", domain="test.local", path="/api")
            assert (await client.get("/api/account/preferences")).status_code == 401

    asyncio.run(scenario())


def test_preferences_validate_values_and_cannot_target_another_user(auth_db):
    with auth_db() as db:
        user = User(google_sub="validation", name="Tester", email="tester@example.com")
        db.add(user)
        db.flush()
        db.add(UserSession(token_hash=token_hash("validation-token"), user_id=user.id, expires_at=utc_now() + timedelta(days=1)))
        db.commit()

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            client.cookies.set(COOKIE_NAME, "validation-token", domain="test.local", path="/api")
            for choices in (
                {"fuel_type": "unknown", "radius_km": 5},
                {"fuel_type": "diesel", "radius_km": -1},
                {"fuel_type": "diesel", "radius_km": 999},
                {"fuel_type": "diesel", "radius_km": 5, "user_id": 999},
            ):
                result = await client.put("/api/account/preferences", json=choices, headers={"origin": settings.frontend_url.rstrip('/')})
                assert result.status_code == 422
            assert (await client.get("/api/account/preferences")).json() == {"fuel_type": "diesel", "radius_km": 5}
        with auth_db() as db:
            assert db.query(UserPreferences).count() == 0

    asyncio.run(scenario())
