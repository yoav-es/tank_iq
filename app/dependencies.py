# app/dependencies.py
"""
TankIQ Dependencies

Pattern: Dependency injection. Routes declare what they need as parameters
(e.g. `service: EntryServiceDep`, `user: CurrentUser`) and FastAPI builds it
for each request:

    request -> database session -> repositories -> services -> route
                                                -> signed-in user -> chosen car

No route creates its own collaborators, so each piece can be replaced in one
place: tests swap the database through create_app(settings).
"""

from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Annotated

from fastapi import Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.auth import AuthService
from app.config import Settings
from app.energy import energy_type
from app.models import DEMO_MAX_ENTRIES_PER_CAR, MAX_ENTRIES_PER_CAR
from app.repositories import (
    FuelEntryRepository,
    SessionRepository,
    UserRepository,
    VehicleRepository,
)
from app.services import EntryService, VehicleService
from app.tables import User, Vehicle

SESSION_COOKIE = "tankiq_session"


def get_settings_dep(request: Request) -> Settings:
    """The settings this application was created with."""
    return request.app.state.settings


SettingsDep = Annotated[Settings, Depends(get_settings_dep)]


def get_session(request: Request) -> Iterator[Session]:
    """
    One database session per request (Unit of Work).

    Everything the request changes is committed together after the route
    returns; if anything raises, all of it is rolled back.
    """
    session = request.app.state.session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# scope="function": commit right after the route returns, before the response
# is sent. With the default ("request") the commit would run after the client
# had already been told "201 Created", and a failed commit would go unnoticed.
SessionDep = Annotated[Session, Depends(get_session, scope="function")]


def get_auth_service(session: SessionDep, settings: SettingsDep) -> AuthService:
    """The authentication service, backed by this request's session."""
    return AuthService(
        UserRepository(session),
        SessionRepository(session),
        session_lifetime=timedelta(days=settings.session_days),
    )


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


# --- Session cookie ---


def set_session_cookie(
    response: Response, token: str, expires_at: datetime, settings: Settings
) -> None:
    """
    Store the session token in the browser.

    HttpOnly: page scripts cannot read it, so injected JavaScript cannot steal it.
    SameSite=Lax: the browser does not send it with requests that other sites
    trigger in the background (one of the CSRF defences; see app/server.py).
    Secure: sent over HTTPS only, when cookie_secure is on.
    """
    response.set_cookie(
        SESSION_COOKIE,
        token,
        expires=expires_at,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )


def clear_session_cookie(response: Response, settings: Settings) -> None:
    """Remove the session cookie from the browser."""
    response.delete_cookie(
        SESSION_COOKIE, httponly=True, samesite="lax", secure=settings.cookie_secure, path="/"
    )


def get_current_user(
    request: Request, response: Response, auth: AuthServiceDep, settings: SettingsDep
) -> User:
    """
    The signed-in user. Raises NotAuthenticatedError (401) without a valid
    session, so a route that declares `user: CurrentUser` is closed to
    anyone who is not signed in.
    """
    token = request.cookies.get(SESSION_COOKIE)
    active = auth.resolve_session(token)
    if active.extended:
        # The session was extended: extend the cookie's lifetime to match
        set_session_cookie(response, token, active.expires_at, settings)
    return active.user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_vehicle_service(session: SessionDep, user: CurrentUser) -> VehicleService:
    """The signed-in user's cars (names, units and currency)."""
    return VehicleService(VehicleRepository(session, user.id))


VehicleServiceDep = Annotated[VehicleService, Depends(get_vehicle_service)]


def get_current_vehicle(
    vehicles: VehicleServiceDep,
    vehicle_id: Annotated[
        int | None,
        Query(description="The car whose fill-ups to use (see /vehicles); default: the first"),
    ] = None,
) -> Vehicle:
    """
    The car a request is about, from ?vehicle_id=. Another user's car is not
    found (404), exactly like a car that does not exist. Without the
    parameter it is the user's first car, so clients written before there
    could be more than one car keep working.
    """
    return vehicles.resolve(vehicle_id)


CurrentVehicle = Annotated[Vehicle, Depends(get_current_vehicle)]


def entry_service_for(session: Session, vehicle: Vehicle, demo: bool = False) -> EntryService:
    """The entry service for one car (its user is the car's user); demo: the
    shared demo account, whose cars hold fewer entries."""
    return EntryService(
        FuelEntryRepository(session, vehicle.user_id, vehicle.id),
        distance_unit=vehicle.distance_unit,
        energy=energy_type(vehicle.energy),
        max_entries=DEMO_MAX_ENTRIES_PER_CAR if demo else MAX_ENTRIES_PER_CAR,
    )


def get_entry_service(
    session: SessionDep, vehicle: CurrentVehicle, user: CurrentUser
) -> EntryService:
    """
    The entry service for the signed-in user's chosen car. Every route that
    uses it is therefore closed to visitors who are not signed in (401), and
    sees only that car's entries (the repository is scoped to user and car).
    """
    return entry_service_for(session, vehicle, demo=user.is_demo)


EntryServiceDep = Annotated[EntryService, Depends(get_entry_service)]
