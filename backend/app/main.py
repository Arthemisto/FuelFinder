from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from app.config import settings
from app.routes.analytics_routes import router as analytics_router
from app.routes.fuel_type_routes import router as fuel_type_router
from app.routes.health_routes import router as health_router
from app.routes.search_routes import router as search_router
from app.routes.station_routes import router as station_router
from app.routes.status_routes import router as status_router
from app.routes.geocoding_routes import router as geocoding_router
from app.routes.auth_routes import router as auth_router
from app.database import engine
from app.models.user_model import User, UserSession, UserPreferences
from app.routes.preference_routes import router as preference_router
from app.security import RateLimitMiddleware, configure_safe_logging

configure_safe_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    User.__table__.create(bind=engine, checkfirst=True)
    UserSession.__table__.create(bind=engine, checkfirst=True)
    UserPreferences.__table__.create(bind=engine, checkfirst=True)
    yield

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

# Temporary signed cookie for OAuth state/nonce; login sessions live in the DB.
if settings.session_secret:
    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.session_secret,
        session_cookie="fuelfinder_oauth",
        max_age=600,
        same_site="lax",
        https_only=settings.secure_cookies,
        path="/api/auth",
    )

app.add_middleware(RateLimitMiddleware, api_limit=settings.api_rate_limit,
                   geocoding_limit=settings.geocoding_rate_limit,
                   geocoding_global_limit=settings.geocoding_global_limit,
                   auth_limit=settings.auth_rate_limit)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(status_router)
app.include_router(fuel_type_router)
app.include_router(station_router)
app.include_router(search_router)
app.include_router(analytics_router)
app.include_router(geocoding_router)
app.include_router(auth_router)
app.include_router(preference_router)
