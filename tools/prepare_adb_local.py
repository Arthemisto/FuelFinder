"""Prepare an ignored local-Docker/ADB profile with hidden password prompts.

Does not connect to a database or display Wallet data. Existing profiles are
preserved unless --update-db-password is explicitly selected.
"""
import argparse
import getpass
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile

from dotenv import dotenv_values
from sqlalchemy.engine import URL, make_url


def compose_literal(value):
    return json.dumps(value, ensure_ascii=False).replace('$', '$$')


def build_profile(root, wallet, username, db_password, wallet_password):
    root, wallet = Path(root).resolve(), Path(wallet).resolve()
    if wallet.is_relative_to(root):
        raise ValueError('Keep the Wallet outside the project.')
    if not re.fullmatch(r'[A-Z][A-Z0-9_]{0,29}', username):
        raise ValueError('Use an unquoted uppercase Oracle username.')
    if not db_password or not wallet_password or any(c in db_password + wallet_password for c in '\r\n\x00'):
        raise ValueError('Passwords must be nonempty and contain no newline/NUL.')
    for filename in ('tnsnames.ora', 'ewallet.pem'):
        if not (wallet / filename).is_file():
            raise ValueError('Required Wallet files are missing.')
    # Parse only service labels. Do not display descriptors, hostnames or keys.
    labels = re.findall(r'^\s*([A-Za-z0-9_]+)\s*=\s*\(', (wallet / 'tnsnames.ora').read_text(encoding='utf-8-sig'), re.M)
    low = [label for label in labels if label.lower().endswith('_low')]
    if len(low) != 1:
        raise ValueError('Expected exactly one LOW service in the new Wallet; no profile written.')
    source = dotenv_values(root / 'backend/.env')
    values = {
        'APP_NAME': 'FuelFinder API', 'APP_VERSION': '1.0.0',
        'ENVIRONMENT': 'local-adb-test',
        'DATABASE_URL': URL.create('oracle+oracledb', username=username, password=db_password,
                                   host=low[0]).render_as_string(hide_password=False),
        'ORACLE_WALLET_HOST_PATH': wallet.as_posix(),
        'ORACLE_WALLET_LOCATION': '/opt/oracle/wallet',
        'ORACLE_WALLET_PASSWORD': wallet_password,
        'FRONTEND_URL': 'http://localhost:18080',
        'CORS_ORIGINS': 'http://localhost:18080',
        'GOOGLE_REDIRECT_URI': 'http://localhost:18000/api/auth/google/callback',
        'GOOGLE_CLIENT_ID': source.get('GOOGLE_CLIENT_ID') or '',
        'GOOGLE_CLIENT_SECRET': source.get('GOOGLE_CLIENT_SECRET') or '',
        'GEOAPIFY_API_KEY': source.get('GEOAPIFY_API_KEY') or '',
        'SESSION_SECRET': secrets.token_urlsafe(48),
        'VITE_SITE_URL': 'http://localhost:18080',
    }
    return values


def write_profile(target, values):
    # Compose double-quoted literals: escape backslashes/quotes and interpolation.
    # Consume this file with Docker Compose, not dotenv_values for its secrets.
    content = '# Private local Docker + Autonomous Database profile. Never commit.\n'
    content += ''.join(f'{key}={compose_literal(value)}\n' for key, value in values.items())
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as stream:
        stream.write(content)


def update_database_password(target, password):
    target = Path(target)
    if target.is_symlink() or not target.is_file():
        raise ValueError('An existing regular ADB profile is required.')
    if not password or any(c in password for c in '\r\n\x00'):
        raise ValueError('Password must be nonempty and contain no newline/NUL.')
    original = target.read_bytes()
    content = original.decode('utf-8')
    matches = list(re.finditer(r'^DATABASE_URL=([^\r\n]+)', content, re.M))
    if len(matches) != 1:
        raise ValueError('Expected exactly one DATABASE_URL.')
    try:
        url = make_url(json.loads(matches[0][1]).replace('$$', '$'))
    except Exception:
        raise ValueError('Unexpected DATABASE_URL format; no changes made.') from None
    if url.drivername != 'oracle+oracledb' or url.username != 'FUELFINDER_APP' or not url.host:
        raise ValueError('Profile must target the FUELFINDER_APP Oracle account.')
    replacement = 'DATABASE_URL=' + compose_literal(url.set(password=password).render_as_string(hide_password=False))
    updated = (content[:matches[0].start()] + replacement + content[matches[0].end():]).encode('utf-8')
    fd, filename = tempfile.mkstemp(prefix='.env.adb.local.', suffix='.tmp', dir=target.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(updated)
        if target.read_bytes() != original:
            raise ValueError('Profile changed concurrently; update cancelled.')
        os.replace(filename, target)
    finally:
        Path(filename).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wallet-dir', type=Path, default=Path.home() / '.fuelfinder/wallets/FUELFINDER-19c')
    parser.add_argument('--update-db-password', action='store_true', help='Update only the existing DATABASE_URL password.')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    target = root / '.env.adb.local'
    if target.exists() and not args.update_db_password:
        raise SystemExit('Existing .env.adb.local preserved; no passwords requested.')
    if args.update_db_password and not target.is_file():
        raise SystemExit('Create .env.adb.local before updating its password.')
    if subprocess.run(['git', 'check-ignore', '-q', '.env.adb.local'], cwd=root).returncode:
        raise SystemExit('Profile must be ignored by Git before writing.')
    if not sys.stdin.isatty():
        raise SystemExit('Run interactively in your own PowerShell; do not pipe passwords.')
    if args.update_db_password:
        password = getpass.getpass('New FUELFINDER_APP password (hidden, without surrounding quotes): ')
        confirmation = getpass.getpass('Repeat the same password (hidden): ')
        if password != confirmation:
            raise SystemExit('Passwords do not match. Profile unchanged.')
        try:
            update_database_password(target, password)
        except (ValueError, OSError):
            raise SystemExit('Password update failed; credentials withheld. Profile was not replaced.') from None
        print('Updated only the database password. Wallet and other settings unchanged.')
        print('No database connection or table changes were performed.')
        return
    db_password = getpass.getpass('FUELFINDER_APP database password (hidden): ')
    wallet_password = getpass.getpass('Wallet download password (hidden): ')
    try:
        values = build_profile(root, args.wallet_dir, 'FUELFINDER_APP', db_password, wallet_password)
        write_profile(target, values)
    except (ValueError, OSError):
        raise SystemExit('Profile preparation failed; credentials were not displayed. Check Wallet files and destination.') from None
    print('Created .env.adb.local (Git-ignored). Existing local profiles unchanged.')
    print('No database connection or table changes were performed.')


if __name__ == '__main__':
    main()
