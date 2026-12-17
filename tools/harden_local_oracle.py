"""Rotate ONLY local Oracle credentials and bind its existing ports to loopback.

Run with backend/.venv Python. Preserves the existing oradata volume. No cloud
profile or Git history is modified. Credentials and Docker output stay private.
"""
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
import time

from dotenv import dotenv_values, set_key
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

root = Path(__file__).resolve().parents[1]


def docker(*args):
    result = subprocess.run(['docker', *args], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError('Local Docker operation failed; credentials were not printed.')
    return result.stdout.strip()


def ready():
    deadline = time.monotonic() + 180
    while subprocess.run(['docker', 'exec', 'oraxe', 'healthcheck.sh'], capture_output=True).returncode:
        if time.monotonic() > deadline:
            raise RuntimeError('Local Oracle readiness timed out.')
        time.sleep(2)


profile = root / 'backend/.env.oracle.local'
docker_profile = root / '.env.docker.local'
url = make_url(dotenv_values(profile)['DATABASE_URL'])
container_url = make_url(dotenv_values(docker_profile)['ORACLE_DATABASE_URL'])
if url.get_backend_name() != 'oracle' or url.host not in ('127.0.0.1', 'localhost'):
    raise SystemExit('Refusing to modify a non-local database.')
if container_url.host != 'oraxe' or container_url.username != url.username:
    raise SystemExit('Docker profile must use the same local Oracle account.')
info = json.loads(docker('inspect', 'oraxe'))[0]
if not any(m.get('Name') == 'oradata' and m['Destination'] == '/opt/oracle/oradata' for m in info['Mounts']):
    raise SystemExit('Expected existing oradata volume; refusing to recreate.')
engine = create_engine(url, connect_args={'tcp_connect_timeout': 5}, hide_parameters=True)
tables = ('stations', 'fuel_types', 'station_fuel_types', 'price_records', 'app_users', 'user_sessions', 'user_preferences')
with engine.connect() as c:
    before = {t: c.execute(text('SELECT COUNT(*) FROM ' + t)).scalar() for t in tables}
# Stay below XE's 30-byte password limit; retain 96 random bits.
new_password = 'Ff_' + secrets.token_hex(12)
files = [profile, docker_profile, root / 'backend/.env']
original = {p: p.read_text(encoding='utf-8') for p in files}
connection = engine.raw_connection()
try:
    connection.driver_connection.changepassword(url.password, new_password)
    try:
        set_key(str(profile), 'DATABASE_URL', url.set(password=new_password).render_as_string(hide_password=False))
        set_key(str(docker_profile), 'ORACLE_DATABASE_URL', container_url.set(password=new_password).render_as_string(hide_password=False))
        # Also update historical local-URL comments; leave cloud and SQLite URLs alone.
        def update(match):
            candidate = make_url(match.group())
            if candidate.host in ('localhost', '127.0.0.1') and candidate.username == url.username:
                return candidate.set(password=new_password).render_as_string(hide_password=False)
            return match.group()
        backend_env = files[2]
        backend_env.write_text(re.sub(r'oracle\+oracledb://[^\s\x27\x22#]+', update, original[backend_env]), encoding='utf-8')
    except Exception:
        connection.driver_connection.changepassword(new_password, url.password)
        for path, content in original.items():
            path.write_text(content, encoding='utf-8')
        raise RuntimeError('Profile update failed; original local credentials restored.') from None
finally:
    connection.close()
    engine.dispose()
new_url = url.set(password=new_password)
with create_engine(new_url, connect_args={'tcp_connect_timeout': 5}, hide_parameters=True).connect() as c:
    c.execute(text('SELECT 1 FROM DUAL'))
print('Local app password rotated; local profiles updated without displaying credentials.')

ports = info['HostConfig']['PortBindings']
if any(p.get('HostIp') not in ('127.0.0.1', '::1') for bindings in ports.values() for p in (bindings or [])):
    if subprocess.run(['docker', 'inspect', 'oraxe-before-loopback'], capture_output=True).returncode == 0:
        raise SystemExit('Backup container already exists; inspect it before proceeding.')
    fd, filename = tempfile.mkstemp(prefix='fuelfinder-oracle-', suffix='.env')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            for value in info['Config']['Env']:
                if '\n' in value or '\r' in value:
                    raise RuntimeError('Unexpected multiline container environment.')
                f.write(value + '\n')
        docker('stop', 'oraxe')
        docker('rename', 'oraxe', 'oraxe-before-loopback')
        try:
            docker('create', '--name', 'oraxe', '--env-file', filename,
                   '--mount', 'type=volume,source=oradata,target=/opt/oracle/oradata',
                   '--publish', '127.0.0.1:1521:1521', '--publish', '127.0.0.1:5500:5500',
                   '--network', 'fuelfinder-local', '--restart', 'unless-stopped', info['Config']['Image'])
            docker('start', 'oraxe')
            ready()
            check = create_engine(new_url, connect_args={'tcp_connect_timeout': 5}, hide_parameters=True)
            with check.connect() as c:
                after = {t: c.execute(text('SELECT COUNT(*) FROM ' + t)).scalar() for t in tables}
                assert after == before, 'Row counts changed.'
            check.dispose()
        except Exception:
            subprocess.run(['docker', 'rm', '-f', 'oraxe'], capture_output=True)
            docker('rename', 'oraxe-before-loopback', 'oraxe')
            docker('start', 'oraxe')
            raise RuntimeError('Port change failed; original container restored with the same data volume.') from None
        docker('rm', 'oraxe-before-loopback')  # No -v: preserve the existing data volume.
    finally:
        Path(filename).unlink(missing_ok=True)
print('Oracle ports are loopback-only; existing data preserved. Restart the local app stack.')
