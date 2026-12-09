# app/account_api.py
"""
TankIQ Account Routes

The signed-in user's own account: download all their data, change the
email address or the password, delete the account. These are the user's rights over their data
(GDPR: access and portability, erasure). Sensitive actions ask for the
current password again.
"""

from datetime import UTC

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import JSONResponse

from app.auth import utc_now
from app.dependencies import (
    SESSION_COOKIE,
    AuthServiceDep,
    CurrentUser,
    SessionDep,
    SettingsDep,
    VehicleServiceDep,
    clear_session_cookie,
    entry_service_for,
)
from app.models import (
    AccountExport,
    AccountInfo,
    EmailChange,
    PasswordChange,
    PasswordConfirmation,
    UserOut,
)
from app.rate_limit import EXPORT_LIMIT, LOGIN_LIMIT, limiter

router = APIRouter(prefix="/account", tags=["Account"])


@router.get("/export", response_model=AccountExport)
@limiter.limit(EXPORT_LIMIT)
def export_my_data(
    request: Request, user: CurrentUser, session: SessionDep, vehicles: VehicleServiceDep
) -> Response:
    """Download everything stored about the user (account, cars and all entries) as JSON."""
    now = utc_now()
    cars = vehicles.list()
    entries = [
        entry
        for car in cars
        for entry in entry_service_for(session, vehicles.resolve(car.id)).list_all()
    ]
    export = AccountExport(
        exported_at=now,
        account=AccountInfo(
            username=user.username,
            email=user.email,
            # SQLite returns times without a zone; they are stored in UTC
            created_at=user.created_at.replace(tzinfo=user.created_at.tzinfo or UTC),
        ),
        vehicles=cars,
        entries=entries,
    )
    filename = f"tankiq-export-{user.username}-{now:%Y%m%d}.json"
    return JSONResponse(
        content=export.model_dump(mode="json"),
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(LOGIN_LIMIT)
def change_password(
    request: Request, change: PasswordChange, user: CurrentUser, auth: AuthServiceDep
) -> None:
    """
    Change the password (the current one is required). Signs out every other
    browser; this one stays signed in.
    """
    auth.change_password(
        user,
        change.current_password,
        change.new_password,
        current_token=request.cookies.get(SESSION_COOKIE, ""),
    )


@router.post("/email", response_model=UserOut)
@limiter.limit(LOGIN_LIMIT)
def change_email(
    request: Request, change: EmailChange, user: CurrentUser, auth: AuthServiceDep
) -> UserOut:
    """Change the email address (right to rectification); the password is required."""
    auth.change_email(user, change.password, change.new_email)
    return UserOut.model_validate(user)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(LOGIN_LIMIT)
def delete_my_account(
    request: Request,
    response: Response,
    confirmation: PasswordConfirmation,
    user: CurrentUser,
    auth: AuthServiceDep,
    settings: SettingsDep,
) -> None:
    """Delete the account, its cars and all entries (the password is required). Cannot be undone."""
    auth.delete_account(user, confirmation.password)
    clear_session_cookie(response, settings)
