# app/api.py
"""
TankIQ API Routes

Thin HTTP layer: each route reads the request, calls one service method
(app/services.py) and turns the result into a response. Entry routes work on
one car: the one named by ?vehicle_id=, or the user's first. Validation comes from
the Pydantic models, database access from the repository, and the service is
provided by dependency injection (app/dependencies.py).

A missing entry raises EntryNotFoundError in the service; app/server.py turns
it into a 404 for every route.
"""

import logging
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Body, Query, Request, Response, status
from sqlalchemy import text

from app import __version__
from app.dependencies import AuthServiceDep, CurrentUser, EntryServiceDep, VehicleServiceDep
from app.models import (
    MAX_BULK_ENTRIES,
    BulkImportResult,
    DetailedStats,
    EntryList,
    FuelEntryCreate,
    FuelEntryDB,
    FuelEntryUpdate,
    PasswordConfirmation,
    VehicleOut,
    VehicleSettings,
)
from app.rate_limit import (
    BULK_LIMIT,
    EXPORT_LIMIT,
    LOGIN_LIMIT,
    PURGE_LIMIT,
    READ_LIMIT,
    WRITE_LIMIT,
    limiter,
)

logger = logging.getLogger(__name__)

router = APIRouter()

# Every rate-limited route takes `request: Request`: SlowAPI needs it to find
# the client's address.


@router.post("/entries/", response_model=FuelEntryDB, status_code=status.HTTP_201_CREATED)
@limiter.limit(WRITE_LIMIT)
def create_fuel_entry(
    request: Request, entry: FuelEntryCreate, service: EntryServiceDep
) -> FuelEntryDB:
    """Create a fuel entry."""
    return service.create(entry)


@router.post("/entries/bulk", response_model=BulkImportResult)
@limiter.limit(BULK_LIMIT)
def bulk_import_entries(
    request: Request,
    rows: Annotated[list[dict[str, Any]], Body(max_length=MAX_BULK_ENTRIES)],
    service: EntryServiceDep,
) -> BulkImportResult:
    """
    Import up to MAX_BULK_ENTRIES entries in one request (used by CSV import).
    Invalid rows are skipped and reported; the valid ones are imported.
    """
    return service.bulk_import(rows)


# NOTE: entry routes use "{entry_id:int}" so "/entries/export" (no slash) is not
# mistaken for an entry ID (422); it falls through and redirects to this route.
@router.get("/entries/export/", tags=["Export"])
@limiter.limit(EXPORT_LIMIT)
def export_entries_csv(
    request: Request,
    service: EntryServiceDep,
    start_date: Annotated[date | None, Query(description="Start date (YYYY-MM-DD)")] = None,
    end_date: Annotated[date | None, Query(description="End date (YYYY-MM-DD)")] = None,
) -> Response:
    """Download entries as CSV, optionally within a date range; 204 when there are none."""
    csv_content = service.export_csv(start_date=start_date, end_date=end_date)
    if csv_content is None:
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    filename = "fuel_log_export"
    if start_date or end_date:
        start = start_date.strftime("%Y%m%d") if start_date else "start"
        end = end_date.strftime("%Y%m%d") if end_date else "end"
        filename = f"fuel_log_{start}_to_{end}"

    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}.csv"},
    )


@router.get("/entries/{entry_id:int}", response_model=FuelEntryDB)
@limiter.limit(READ_LIMIT)
def read_fuel_entry(request: Request, entry_id: int, service: EntryServiceDep) -> FuelEntryDB:
    """One entry by ID."""
    return service.get(entry_id)


@router.get("/entries/", response_model=EntryList)
@limiter.limit(READ_LIMIT)
def list_entries_and_stats(request: Request, service: EntryServiceDep) -> EntryList:
    """All of the car's entries, newest first, with overall statistics."""
    return service.list_with_stats()


# Health endpoint for container orchestration and readiness checks; not rate limited.
@router.get("/health", tags=["Maintenance"])
def health_check(request: Request, response: Response) -> dict:
    """
    "ok" only when the database answers too: an API that cannot reach its
    database is not healthy, and Docker then marks the container unhealthy.
    The error itself is logged, not shown.
    """
    try:
        with request.app.state.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        logger.exception("Health check: the database did not answer.")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "unavailable", "database": "unreachable", "version": __version__}
    return {"status": "ok", "database": "ok", "version": __version__}


@router.get("/stats/", response_model=DetailedStats, tags=["Statistics"])
@limiter.limit(READ_LIMIT)
def get_detailed_stats(request: Request, service: EntryServiceDep) -> DetailedStats:
    """Overall, monthly and yearly statistics."""
    return service.detailed_stats()


@router.put("/entries/{entry_id:int}", response_model=FuelEntryDB)
@limiter.limit(WRITE_LIMIT)
def update_fuel_entry(
    request: Request, entry_id: int, entry: FuelEntryUpdate, service: EntryServiceDep
) -> FuelEntryDB:
    """Replace an entry's values."""
    return service.update(entry_id, entry)


@router.delete("/entries/{entry_id:int}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(WRITE_LIMIT)
def delete_fuel_entry(request: Request, entry_id: int, service: EntryServiceDep) -> None:
    """Delete one entry."""
    service.delete(entry_id)


@router.delete("/entries/", status_code=status.HTTP_204_NO_CONTENT, tags=["Maintenance"])
@limiter.limit(PURGE_LIMIT)
def purge_all_entries(
    request: Request,
    confirmation: PasswordConfirmation,
    user: CurrentUser,
    auth: AuthServiceDep,
    service: EntryServiceDep,
) -> None:
    """Delete ALL of the car's entries; the password must be confirmed (403 if wrong)."""
    auth.confirm_password(user, confirmation.password)
    service.delete_all()


# --- Cars ---


@router.get("/vehicles", response_model=list[VehicleOut], tags=["Vehicles"])
@limiter.limit(READ_LIMIT)
def list_vehicles(request: Request, service: VehicleServiceDep) -> list[VehicleOut]:
    """
    The user's cars, oldest first: each with its name, and the units and
    currency the app shows its fill-ups in. Never empty: an account gets its
    first car (fuel, km, litres, km/L, ILS) when it first asks.
    """
    return service.list()


@router.post(
    "/vehicles",
    response_model=VehicleOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Vehicles"],
)
@limiter.limit(WRITE_LIMIT)
def create_vehicle(
    request: Request, settings: VehicleSettings, service: VehicleServiceDep
) -> VehicleOut:
    """
    Add a car (up to MAX_VEHICLES per account; 422 past that). `energy` is
    fuel or electric; units left out are that energy's defaults.
    """
    return service.create(settings)


@router.get("/vehicles/{vehicle_id}", response_model=VehicleOut, tags=["Vehicles"])
@limiter.limit(READ_LIMIT)
def read_vehicle(request: Request, vehicle_id: int, service: VehicleServiceDep) -> VehicleOut:
    """One car (404 for a car that does not exist or is another user's)."""
    return service.get(vehicle_id)


@router.put("/vehicles/{vehicle_id}", response_model=VehicleOut, tags=["Vehicles"])
@limiter.limit(WRITE_LIMIT)
def update_vehicle(
    request: Request, vehicle_id: int, settings: VehicleSettings, service: VehicleServiceDep
) -> VehicleOut:
    """
    Change a car's name, what it runs on, units or currency. Entries are
    stored in km and the car's base unit (litres or kWh), so none of them
    change. What the car runs on can change only while it has no entries (422).
    """
    return service.update(vehicle_id, settings)


@router.delete("/vehicles/{vehicle_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Vehicles"])
@limiter.limit(LOGIN_LIMIT)
def delete_vehicle(
    request: Request,
    vehicle_id: int,
    confirmation: PasswordConfirmation,
    user: CurrentUser,
    auth: AuthServiceDep,
    service: VehicleServiceDep,
) -> None:
    """
    Delete a car and all its fill-ups; the password must be confirmed (403 if
    wrong). The last car cannot be deleted (422).
    """
    auth.confirm_password(user, confirmation.password)
    service.delete(vehicle_id)
