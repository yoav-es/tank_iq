# app/auth_api.py
"""
TankIQ Authentication Routes

Sign in, sign out, and "who am I". There is no sign-up route: accounts are
created with `python -m app.cli create-user`.
"""

from fastapi import APIRouter, HTTPException, Request, Response, status

from app.dependencies import (
    SESSION_COOKIE,
    AuthServiceDep,
    CurrentUser,
    SessionDep,
    SettingsDep,
    clear_session_cookie,
    set_session_cookie,
)
from app.models import DemoAvailability, LoginRequest, UserOut
from app.rate_limit import DEMO_LIMIT, LOGIN_LIMIT, limiter
from app.seed import reset_demo_if_idle

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=UserOut)
@limiter.limit(LOGIN_LIMIT)
def login(
    request: Request,
    response: Response,
    credentials: LoginRequest,
    auth: AuthServiceDep,
    settings: SettingsDep,
) -> UserOut:
    """
    Sign in with username (or email) and password; sets the session cookie.
    Wrong credentials return 401 without saying which part was wrong.
    """
    # Signing in again from the same browser replaces its previous session
    auth.end_session(request.cookies.get(SESSION_COOKIE))
    user = auth.authenticate(credentials.login, credentials.password)
    new_session = auth.start_session(user)
    set_session_cookie(response, new_session.token, new_session.expires_at, settings)
    return UserOut.model_validate(user)


@router.get("/demo", response_model=DemoAvailability)
def demo_availability(settings: SettingsDep) -> DemoAvailability:
    """Whether the sign-in page offers "Try the demo"."""
    return DemoAvailability(available=settings.demo_login)


@router.post("/demo", response_model=UserOut)
@limiter.limit(DEMO_LIMIT)
def demo_login(
    request: Request,
    response: Response,
    auth: AuthServiceDep,
    settings: SettingsDep,
    session: SessionDep,
) -> UserOut:
    """
    Sign in to the shared demo account without a password. Only when
    TANKIQ_DEMO_LOGIN is on and the demo account exists (python -m app.seed).
    After 30 minutes without a demo sign-in, the demo data is put back first.
    """
    if not settings.demo_login:
        raise HTTPException(status_code=404, detail="The demo is not available.")
    auth.end_session(request.cookies.get(SESSION_COOKIE))
    reset_demo_if_idle(session)
    new_session = auth.start_demo_session()
    if new_session is None:
        raise HTTPException(status_code=404, detail="The demo is not available.")
    set_session_cookie(response, new_session.token, new_session.expires_at, settings)
    return UserOut.model_validate(auth.resolve_session(new_session.token).user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request, response: Response, auth: AuthServiceDep, settings: SettingsDep
) -> None:
    """Sign out: ends the session on the server and removes the cookie."""
    auth.end_session(request.cookies.get(SESSION_COOKIE))
    clear_session_cookie(response, settings)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    """The signed-in user, or 401 when not signed in."""
    return UserOut.model_validate(user)
