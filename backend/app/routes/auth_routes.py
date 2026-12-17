from urllib.parse import urlsplit

import httpx
from authlib.integrations.base_client.errors import OAuthError
from authlib.integrations.starlette_client import OAuth
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from joserfc.errors import JoseError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.schemas.auth_schema import AuthResponse, UserResponse
from app.services.auth_service import (
    COOKIE_NAME, create_session, end_session, find_or_create_user, get_session_user,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])
oauth = OAuth()
google = oauth.register(
    name="google",
    client_id=settings.google_client_id,
    client_secret=settings.google_client_secret,
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile", "code_challenge_method": "S256"},
)


@router.get("/google/login")
async def google_login(request: Request):
    if not all((settings.google_client_id, settings.google_client_secret, settings.session_secret)):
        raise HTTPException(503, "Google sign-in is not configured.")
    return await google.authorize_redirect(request, settings.google_redirect_uri)


@router.get("/google/callback")
async def google_callback(request: Request, db: Session = Depends(get_db)):
    if not settings.session_secret:
        raise HTTPException(503, "Google sign-in is not configured.")
    try:
        token = await google.authorize_access_token(request)
    except (OAuthError, httpx.HTTPError, ValueError, JoseError):
        if "session" in request.scope:
            request.session.clear()
        return RedirectResponse(f"{settings.frontend_url.rstrip('/')}?auth_error=google", status_code=303)

    identity = token.get("userinfo")
    if "session" in request.scope:
        request.session.clear()
    if not identity or not identity.get("sub") or not identity.get("email") or identity.get("email_verified") is not True:
        raise HTTPException(400, "Google did not provide a verified identity.")

    user = find_or_create_user(db, identity)
    response = RedirectResponse(settings.frontend_url, status_code=303)
    response.headers["Cache-Control"] = "no-store"
    create_session(db, user, request, response)
    return response


@router.get("/me", response_model=AuthResponse)
def current_user(request: Request, response: Response, db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    user = get_session_user(db, request)
    return AuthResponse(user=UserResponse(name=user.name, email=user.email) if user else None)


@router.post("/logout", status_code=204)
def logout(request: Request, db: Session = Depends(get_db)):
    # A hostile website must not be able to end a user's session.
    origin = request.headers.get("origin")
    frontend = urlsplit(settings.frontend_url)
    expected_origin = f"{frontend.scheme}://{frontend.netloc}"
    if origin != expected_origin:
        raise HTTPException(403, "Untrusted request origin.")
    end_session(db, request)
    if "session" in request.scope:
        request.session.clear()
    response = Response(status_code=204, headers={"Cache-Control": "no-store"})
    response.delete_cookie(COOKIE_NAME, path="/api", secure=settings.secure_cookies, httponly=True, samesite="lax")
    return response
