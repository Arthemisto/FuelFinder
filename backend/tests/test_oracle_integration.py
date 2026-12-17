"""Opt-in LOCAL Oracle checks; run with run-oracle-tests.ps1.

Google's response is mocked. SQL, transactions, IDs, sessions and preferences
use the real local Oracle. Core seed data is read, never regenerated.
"""
import asyncio
import os
from datetime import timedelta
from uuid import uuid4
from unittest.mock import AsyncMock

import httpx
import pytest
from sqlalchemy import create_engine, delete, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.database import get_db
from app.main import app
from app.models.user_model import User, UserPreferences, UserSession
from app.routes.auth_routes import google
from app.services.auth_service import COOKIE_NAME, token_hash, utc_now

ORACLE_URL = os.environ.get('FUELFINDER_ORACLE_TEST_URL', '')
pytestmark = pytest.mark.skipif(not ORACLE_URL, reason='Run run-oracle-tests.ps1 for opt-in local Oracle tests.')
CORE_TABLES = ('stations', 'fuel_types', 'station_fuel_types', 'price_records')


def core_counts(engine):
    with engine.connect() as connection:
        return {name: connection.execute(text('SELECT COUNT(*) FROM ' + name)).scalar() for name in CORE_TABLES}


@pytest.fixture(scope='module')
def oracle_factory():
    url = make_url(ORACLE_URL)
    if url.get_backend_name() != 'oracle' or url.host not in ('localhost', '127.0.0.1'):
        pytest.fail('These tests are limited to LOCAL Oracle.')
    engine = create_engine(url, connect_args={'tcp_connect_timeout': 5}, hide_parameters=True)
    before = core_counts(engine)
    # Add only missing auth tables, in FK order. Never drop or seed tables.
    for model in (User, UserSession, UserPreferences):
        model.__table__.create(engine, checkfirst=True)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    try:
        assert core_counts(engine) == before, 'Existing fuel-data row counts changed.'
    finally:
        engine.dispose()


@pytest.fixture
def oracle_case(oracle_factory):
    subject = 'fuelfinder-test-' + uuid4().hex

    def override_db():
        with oracle_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    try:
        yield oracle_factory, subject
    finally:
        app.dependency_overrides.pop(get_db, None)
        # Delete only this test's uniquely identified synthetic account/data.
        with oracle_factory() as db:
            user = db.query(User).filter(User.google_sub == subject).first()
            if user is not None:
                db.execute(delete(UserPreferences).where(UserPreferences.user_id == user.id))
                db.execute(delete(UserSession).where(UserSession.user_id == user.id))
                db.delete(user)
                db.commit()


def test_existing_fuel_api_with_oracle(oracle_case):
    async def scenario():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
            status = await client.get('/api/status')
            assert status.status_code == 200
            assert status.json()['databaseStatus'] == 'connected'
            assert status.json()['environment'] == 'oracle-local-test'
            stations = await client.get('/api/stations')
            assert stations.status_code == 200 and len(stations.json()) == 25
            fuels = await client.get('/api/fuel-types')
            assert fuels.status_code == 200 and len(fuels.json()) == 6
            result = await client.get('/api/search', params={
                'latitude': 56.9496, 'longitude': 24.1052, 'radius_km': 10, 'fuel_type': 'diesel',
            })
            assert result.status_code == 200
            assert result.json()['stations']
            assert all(station['distance_km'] <= 10 for station in result.json()['stations'])
            for path, key in (('/api/analytics/fuel-trends', 'trends'), ('/api/analytics/forecast', 'forecasts')):
                response = await client.get(path)
                assert response.status_code == 200 and response.json()[key]

    asyncio.run(scenario())


@pytest.mark.parametrize('name', ['Oracle test user', None])
def test_oracle_account_lifecycle(oracle_case, monkeypatch, name):
    factory, subject = oracle_case
    identity = {'sub': subject, 'email': 'oracle-smoke@example.invalid', 'name': name, 'email_verified': True}
    monkeypatch.setattr(google, 'authorize_access_token', AsyncMock(return_value={'userinfo': identity}))

    async def scenario():
        transport = httpx.ASGITransport(app=app)
        headers = {'origin': settings.frontend_url.rstrip('/')}
        async with httpx.AsyncClient(transport=transport, base_url='http://test') as client:
            assert (await client.get('/api/auth/google/callback')).status_code == 303
            account = (await client.get('/api/auth/me')).json()['user']
            assert account['name'] == (name or identity['email'])
            choices = {'fuel_type': 'diesel_plus', 'radius_km': 20}
            assert (await client.put('/api/account/preferences', json=choices, headers=headers)).status_code == 200
            assert (await client.get('/api/account/preferences')).json() == choices
            async with httpx.AsyncClient(transport=transport, base_url='http://test') as guest:
                assert (await guest.get('/api/account/preferences')).status_code == 401
            old_token = client.cookies.get(COOKIE_NAME)
            assert (await client.post('/api/auth/logout', headers=headers)).status_code == 204
            client.cookies.set(COOKIE_NAME, old_token, domain='test.local', path='/api')
            assert (await client.get('/api/auth/me')).json()['user'] is None
            assert (await client.get('/api/auth/google/callback')).status_code == 303
            assert (await client.get('/api/account/preferences')).json() == choices
            token = client.cookies.get(COOKIE_NAME)
            with factory() as db:
                assert db.query(User).filter(User.google_sub == subject).count() == 1
                session = db.get(UserSession, token_hash(token))
                assert session is not None
                session.expires_at = utc_now() - timedelta(seconds=2)
                db.commit()
            assert (await client.get('/api/auth/me')).json()['user'] is None
            assert (await client.get('/api/account/preferences')).status_code == 401

    asyncio.run(scenario())
