import pytest
from pydantic import ValidationError

from app.config import Settings


def cloud(**overrides):
    values = dict(ENVIRONMENT='oracle-cloud-vm', FRONTEND_URL='https://fuel.example',
                  GOOGLE_REDIRECT_URI='https://fuel.example/api/auth/google/callback',
                  CORS_ORIGINS='https://fuel.example', GOOGLE_CLIENT_ID='test-client',
                  GOOGLE_CLIENT_SECRET='fixture-' + 'google-secret', SESSION_SECRET='s' * 48)
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_cloud_requires_secure_cookies_and_https():
    assert cloud().secure_cookies
    for overrides in [dict(FRONTEND_URL='http://fuel.example'), dict(SESSION_SECRET='short'),
                      dict(GOOGLE_REDIRECT_URI='http://fuel.example/api/auth/google/callback'),
                      dict(CORS_ORIGINS='http://localhost:5173')]:
        with pytest.raises(ValidationError) as error:
            cloud(**overrides)
        assert 'fixture-google-secret' not in str(error.value)


def test_local_sqlite_and_oracle_keep_http_compatibility():
    for environment in ['local', 'sqlite-local-docker', 'oracle-local-docker']:
        settings = cloud(ENVIRONMENT=environment, FRONTEND_URL='http://127.0.0.1:8080', SESSION_SECRET='')
        assert not settings.secure_cookies
