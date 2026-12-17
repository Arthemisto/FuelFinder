from urllib.parse import urlsplit

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = Field(default="FuelFinder API", validation_alias="APP_NAME")
    app_version: str = Field(default="1.0.0", validation_alias="APP_VERSION")
    environment: str = Field(default="local", validation_alias="ENVIRONMENT")
    database_url: str = Field(
        default="sqlite:///./data/fuelfinder.db",
        validation_alias="DATABASE_URL",
    )
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        validation_alias="CORS_ORIGINS",
    )
    oracle_wallet_location: str | None = Field(
        default=None,
        validation_alias="ORACLE_WALLET_LOCATION",
    )
    oracle_wallet_password: str | None = Field(
        default=None,
        validation_alias="ORACLE_WALLET_PASSWORD",
    )
    geoapify_api_key: str = Field(
        default="",
        validation_alias="GEOAPIFY_API_KEY",
    )
    google_client_id: str = Field(default="", validation_alias="GOOGLE_CLIENT_ID")
    google_client_secret: str = Field(default="", validation_alias="GOOGLE_CLIENT_SECRET")
    google_redirect_uri: str = Field(
        default="http://127.0.0.1:8000/api/auth/google/callback",
        validation_alias="GOOGLE_REDIRECT_URI",
    )
    frontend_url: str = Field(default="http://127.0.0.1:5173", validation_alias="FRONTEND_URL")
    session_secret: str = Field(default="", validation_alias="SESSION_SECRET")
    api_rate_limit: int = Field(default=180, ge=1, le=10000, validation_alias="API_RATE_LIMIT_PER_MINUTE")
    geocoding_rate_limit: int = Field(default=10, ge=1, le=1000, validation_alias="GEOCODING_RATE_LIMIT_PER_MINUTE")
    geocoding_global_limit: int = Field(default=30, ge=1, le=10000, validation_alias="GEOCODING_GLOBAL_RATE_LIMIT_PER_MINUTE")
    auth_rate_limit: int = Field(default=10, ge=1, le=1000, validation_alias="AUTH_RATE_LIMIT_PER_MINUTE")

    @property
    def secure_cookies(self) -> bool:
        return urlsplit(self.frontend_url).scheme == "https"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        hide_input_in_errors=True,
    )

    @model_validator(mode='after')
    def validate_cloud_security(self):
        if self.environment.lower().startswith(('production', 'oracle-cloud')):
            frontend = urlsplit(self.frontend_url)
            callback = urlsplit(self.google_redirect_uri)
            if (frontend.scheme != 'https' or not frontend.netloc or frontend.username
                    or frontend.path not in ('', '/') or frontend.query or frontend.fragment):
                raise ValueError('Production FRONTEND_URL must be an HTTPS origin.')
            if (callback.scheme != 'https' or not callback.netloc or callback.username
                    or callback.path != '/api/auth/google/callback' or callback.query or callback.fragment):
                raise ValueError('Production Google callback must use HTTPS and the auth callback path.')
            if not self.google_client_id or not self.google_client_secret or len(self.session_secret) < 32:
                raise ValueError('Production requires Google credentials and a random SESSION_SECRET of at least 32 characters.')
            if self.frontend_url.rstrip('/') not in self.cors_origin_list or any(not o.startswith('https://') for o in self.cors_origin_list):
                raise ValueError('Production CORS must include the frontend and allow HTTPS origins only.')
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


settings = Settings()
