"""Verify local Docker sessions/preferences, optionally across a backend restart.

Creates and removes only a uniquely named synthetic account. Never signs in to
Google or prints cookies, credentials or existing account information.
Run with backend/.venv Python from any directory.
"""
import argparse
from datetime import timedelta
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

import httpx
from dotenv import dotenv_values
from sqlalchemy import create_engine, delete, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--database', choices=('oracle', 'sqlite'), required=True)
parser.add_argument('--restart-backend', action='store_true')
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
base = 'http://127.0.0.1:8080'
with httpx.Client(base_url=base, timeout=20, trust_env=False) as client:
    status = client.get('/api/status')
    status.raise_for_status()
    if status.json()['environment'] != args.database + '-local-docker':
        raise SystemExit('Start the matching LOCAL Docker mode first.')

if args.database == 'oracle':
    url = make_url(dotenv_values(root / '.env.docker.local')['ORACLE_DATABASE_URL'])
    if url.get_backend_name() != 'oracle' or url.host != 'oraxe':
        raise SystemExit('Only the local oraxe container is supported.')
    url = url.set(host='127.0.0.1')
    connect_args = {'tcp_connect_timeout': 5}
else:
    path = root / 'backend/data/fuelfinder.db'
    if not path.is_file():
        raise SystemExit('Existing SQLite file required.')
    url = make_url('sqlite:///' + path.as_posix())
    connect_args = {}

# Models share the application's metadata; select the local URL before import.
os.environ.update(DATABASE_URL=url.render_as_string(hide_password=False), ORACLE_WALLET_LOCATION='')
sys.path.insert(0, str(root / 'backend'))
from app.models.user_model import User, UserPreferences, UserSession
from app.services.auth_service import COOKIE_NAME, token_hash, utc_now

engine = create_engine(url, connect_args=connect_args, hide_parameters=True, pool_pre_ping=True)
subject = 'fuelfinder-persistence-test-' + uuid4().hex
token = uuid4().hex + uuid4().hex
core_tables = ('stations', 'fuel_types', 'station_fuel_types', 'price_records')


def counts():
    with engine.connect() as connection:
        return {name: connection.execute(text('SELECT COUNT(*) FROM ' + name)).scalar() for name in core_tables}


before = counts()
try:
    with Session(engine) as db:
        user = User(google_sub=subject, name='Persistence test', email='persistence@example.invalid')
        db.add(user)
        db.flush()
        db.add(UserSession(token_hash=token_hash(token), user_id=user.id, expires_at=utc_now() + timedelta(minutes=10)))
        db.commit()
    with httpx.Client(base_url=base, timeout=20, trust_env=False) as client:
        client.cookies.set(COOKIE_NAME, token, domain='127.0.0.1', path='/api')
        choices = {'fuel_type': 'petrol95', 'radius_km': 20}
        result = client.put('/api/account/preferences', json=choices, headers={'Origin': base})
        result.raise_for_status()
        if args.restart_backend:
            subprocess.run(['docker', 'restart', 'fuelfinder-local-backend-1'], check=True, stdout=subprocess.DEVNULL)
            deadline = time.monotonic() + 60
            while True:
                try:
                    result = client.get('/api/status')
                    if result.status_code == 200 and result.json()['databaseStatus'] == 'connected':
                        break
                except httpx.RequestError:
                    pass
                if time.monotonic() >= deadline:
                    raise RuntimeError('Backend did not recover after restart.')
                time.sleep(1)
        assert client.get('/api/auth/me').json()['user']['name'] == 'Persistence test'
        assert client.get('/api/account/preferences').json() == choices
        result = client.post('/api/auth/logout', headers={'Origin': base})
        assert result.status_code == 204
        # Even replaying the old cookie cannot revive a logged-out session.
        client.cookies.set(COOKIE_NAME, token, domain='127.0.0.1', path='/api')
        assert client.get('/api/auth/me').json() == {'user': None}
        assert client.get('/api/account/preferences').status_code == 401
    assert counts() == before, 'Existing fuel-data counts changed.'
    print(args.database + ': session/preferences persistence and logout verified.')
finally:
    with Session(engine) as db:
        user = db.query(User).filter(User.google_sub == subject).one_or_none()
        if user:
            db.execute(delete(UserPreferences).where(UserPreferences.user_id == user.id))
            db.execute(delete(UserSession).where(UserSession.user_id == user.id))
            db.delete(user)
            db.commit()
    engine.dispose()
