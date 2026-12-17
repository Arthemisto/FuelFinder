"""Create the untracked local Docker profile without printing credentials."""
from pathlib import Path
import secrets

from dotenv import dotenv_values, set_key
from sqlalchemy.engine import make_url

root = Path(__file__).resolve().parents[1]
target = root / '.env.docker.local'
if target.exists():
    raise SystemExit('Existing .env.docker.local preserved. Edit it locally if needed.')
backend = dotenv_values(root / 'backend/.env')
oracle = dotenv_values(root / 'backend/.env.oracle.local').get('DATABASE_URL')
oracle_url = ''
if oracle:
    parsed = make_url(oracle)
    if parsed.get_backend_name() != 'oracle' or parsed.host not in ('localhost', '127.0.0.1'):
        raise SystemExit('Only a local Oracle profile may be copied.')
    oracle_url = parsed.set(host='oraxe').render_as_string(hide_password=False)
values = {
    'APP_NAME': 'FuelFinder API', 'APP_VERSION': '1.0.0',
    'ORACLE_DATABASE_URL': oracle_url,
    'GOOGLE_CLIENT_ID': backend.get('GOOGLE_CLIENT_ID') or '',
    'GOOGLE_CLIENT_SECRET': backend.get('GOOGLE_CLIENT_SECRET') or '',
    'GOOGLE_REDIRECT_URI': 'http://127.0.0.1:8000/api/auth/google/callback',
    'FRONTEND_URL': 'http://127.0.0.1:8080',
    'CORS_ORIGINS': 'http://127.0.0.1:8080',
    'SESSION_SECRET': backend.get('SESSION_SECRET') or secrets.token_urlsafe(48),
    'GEOAPIFY_API_KEY': backend.get('GEOAPIFY_API_KEY') or '',
    'VITE_SITE_URL': 'http://127.0.0.1:8080',
}
target.write_text('# Local Docker profile. Never commit or print its contents.\n', encoding='utf-8')
for key, value in values.items():
    set_key(str(target), key, value)
print('Local Docker profile created. Credentials were not displayed.')
