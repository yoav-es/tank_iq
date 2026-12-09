# app/services.py
"""
TankIQ Services

Pattern: Service layer. EntryService holds the application's use cases
(create an entry, import a file, compute statistics, export) and knows neither
HTTP nor SQL:
    - routes (app/api.py) translate HTTP to service calls and back;
    - the repository (app/repositories.py) does the database access;
    - the service sits between them and holds the rules.
This keeps each rule in one place and lets it be reused by other entry points
(a CLI seed script, a background job) without going through HTTP.
"""

import logging
from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import ValidationError

from app.energy import FUEL, EnergyType, energy_type
from app.models import (
    DEFAULT_VEHICLE,
    MAX_DISTANCE_KM,
    MAX_ENTRIES_PER_CAR,
    MAX_VEHICLES,
    BulkImportResult,
    BulkImportSkipped,
    DetailedStats,
    EntryList,
    FuelEntryBase,
    FuelEntryCreate,
    FuelEntryDB,
    FuelEntryUpdate,
    TimePeriodStats,
    VehicleOut,
    VehicleSettings,
)
from app.repositories import FuelEntryRepository, PeriodTotals, VehicleRepository
from app.tables import FuelEntry, Vehicle
from app.utils import (
    calculate_entry_stats,
    convert_entries_to_csv,
    overall_stats_from_totals,
    to_cents,
)

logger = logging.getLogger(__name__)


class EntryNotFoundError(Exception):
    """The requested entry does not exist (reported to clients as 404)."""

    def __init__(self, entry_id: int):
        super().__init__(f"Entry {entry_id} not found")
        self.entry_id = entry_id


class EntryRuleError(Exception):
    """
    An entry breaks a rule that depends on the car's other entries, such as
    odometer readings going up with the date (reported to clients as 422).
    """


# --- Conversions between storage (ORM) and API (Pydantic) shapes ---


def _to_row(data: FuelEntryBase) -> dict[str, Any]:
    """Column values for a validated entry (the API sends dates as YYYY-MM-DD text)."""
    return {
        "date": date.fromisoformat(data.date),
        "amount": data.amount,
        "price_per_unit": data.price_per_unit,
        "distance": data.distance,
        "notes": data.notes,
        "odometer": data.odometer,
    }


def _to_dict(entry: FuelEntry) -> dict[str, Any]:
    """Plain values of a stored entry, with the date as YYYY-MM-DD text."""
    return {
        "id": entry.id,
        "date": entry.date.isoformat(),
        "amount": entry.amount,
        "price_per_unit": entry.price_per_unit,
        "distance": entry.distance,
        "notes": entry.notes,
        "odometer": entry.odometer,
    }


def _to_api(entry: FuelEntry) -> FuelEntryDB:
    """A stored entry plus its calculated fields (total cost, km/L)."""
    stats = calculate_entry_stats(entry.amount, entry.price_per_unit, entry.distance)
    return FuelEntryDB.model_validate({**_to_dict(entry), "vehicle_id": entry.vehicle_id, **stats})


def _to_period_stats(totals: PeriodTotals) -> TimePeriodStats:
    """Database sums for a period, with averages and a label like 2024 or 2024-11."""
    label = f"{totals.year:04d}"
    if totals.month is not None:
        label += f"-{totals.month:02d}"
    amount, cost = totals.total_amount, totals.total_cost
    return TimePeriodStats(
        period_label=label,
        total_amount=float(to_cents(amount)),
        total_cost=float(to_cents(cost)),
        total_distance=round(totals.total_distance, 2),
        count=totals.count,
        average_km_per_unit=round(totals.total_distance / float(amount), 2) if amount else 0.0,
        average_cost_per_unit=float(to_cents(cost / amount)) if amount else 0.0,
    )


def _validation_reason(exc: ValidationError) -> str:
    """The validation messages of one rejected row, joined into one readable line."""
    return "; ".join(err["msg"].removeprefix("Value error, ") for err in exc.errors())


KM_PER_MILE = 1.609344


class VehicleNotFoundError(Exception):
    """The requested car does not exist, or is another user's (reported as 404)."""

    def __init__(self, vehicle_id: int):
        super().__init__(f"Vehicle {vehicle_id} not found")
        self.vehicle_id = vehicle_id


class VehicleRuleError(Exception):
    """A change to the user's cars that is not allowed (reported to clients as 422)."""


class VehicleService:
    """
    The user's cars: their names, and the units and currency the app shows.

    An account always has at least one car once it is used: the first is
    created with the defaults (fuel, km, litres, km/L, ILS) when it is first asked
    for, and the last one cannot be deleted.
    """

    def __init__(self, repository: VehicleRepository):
        self.repository = repository

    def list(self) -> list[VehicleOut]:
        """The user's cars, oldest first (never empty)."""
        self._first_or_create()
        return [VehicleOut.model_validate(vehicle) for vehicle in self.repository.list()]

    def get(self, vehicle_id: int) -> VehicleOut:
        return VehicleOut.model_validate(self.resolve(vehicle_id))

    def resolve(self, vehicle_id: int | None = None) -> Vehicle:
        """The car a request is about: the one named, or the user's first."""
        if vehicle_id is None:
            return self._first_or_create()
        vehicle = self.repository.get(vehicle_id)
        if vehicle is None:
            raise VehicleNotFoundError(vehicle_id)
        return vehicle

    def create(self, settings: VehicleSettings) -> VehicleOut:
        if self.repository.count() >= MAX_VEHICLES:
            raise VehicleRuleError(f"An account can have up to {MAX_VEHICLES} cars.")
        vehicle = self.repository.add(Vehicle(**settings.model_dump()))
        logger.info("Created vehicle %s.", vehicle.id)
        return VehicleOut.model_validate(vehicle)

    def update(self, vehicle_id: int | None, settings: VehicleSettings) -> VehicleOut:
        """
        Change a car's name, units or currency (the first car when no id is
        given). What it runs on can change only while it has no entries: their
        amounts would otherwise change meaning (litres would become kWh).
        """
        vehicle = self.resolve(vehicle_id)
        if settings.energy != vehicle.energy and self.repository.has_entries(vehicle.id):
            kind = energy_type(vehicle.energy)
            raise VehicleRuleError(
                f"{vehicle.name} already has {kind.entry_name}s, so it stays {kind.car_name}. "
                "Add another car for the other kind."
            )
        for field, value in settings.model_dump().items():
            setattr(vehicle, field, value)
        logger.info("Updated vehicle %s.", vehicle.id)
        return VehicleOut.model_validate(vehicle)

    def delete(self, vehicle_id: int) -> None:
        """Delete a car and its entries; the last car stays."""
        vehicle = self.resolve(vehicle_id)
        if self.repository.count() <= 1:
            raise VehicleRuleError("This is your only car: add another before deleting it.")
        self.repository.delete(vehicle)
        logger.warning("Deleted vehicle %s and its entries.", vehicle_id)

    def reset(self) -> Vehicle:
        """
        Back to one car with the default name, units and currency, and none of
        the others (the daily demo reset). Returns that car.
        """
        first = self._first_or_create()
        for vehicle in self.repository.list():
            if vehicle.id != first.id:
                self.repository.delete(vehicle)
        self.update(first.id, DEFAULT_VEHICLE)
        return first

    def _first_or_create(self) -> Vehicle:
        """
        The user's first car, created with the default settings when there is
        none yet (a new account's first request). Two first requests at once
        must not create two cars: the second waits for the first's lock on the
        user, then finds the car it created.
        """
        vehicle = self.repository.first()
        if vehicle is not None:
            return vehicle
        self.repository.lock_owner()
        vehicle = self.repository.first()  # created while this request waited?
        if vehicle is None:
            vehicle = self.repository.add(Vehicle(**DEFAULT_VEHICLE.model_dump()))
            logger.info("Created the default vehicle %s.", vehicle.id)
        return vehicle


class EntryService:
    """
    Use cases for the entries of one car: fill-ups of a fuel car, charges of
    an electric one. The car's energy type (app/energy.py) decides what an
    amount may be; everything else is the same for both.
    """

    def __init__(
        self,
        repository: FuelEntryRepository,
        distance_unit: str = "km",
        energy: EnergyType = FUEL,
        max_entries: int = MAX_ENTRIES_PER_CAR,
    ):
        self.repository = repository
        # Only for messages: distances in them are given in the car's unit
        self.distance_unit = distance_unit
        self.energy = energy
        # How many entries the car may hold (less on the shared demo)
        self.max_entries = max_entries

    def _full_message(self) -> str:
        return f"This car is full: it can hold up to {self.max_entries:,} entries."

    def _amount_problem(self, data: FuelEntryBase) -> str | None:
        """Why the amount or price does not suit this car, or None."""
        return self.energy.check_amount(data.amount) or self.energy.check_price(data.price_per_unit)

    def _distance_text(self, km: float) -> str:
        """A distance for a message, in the car's unit: "10,000 km" or "6,214 mi"."""
        if self.distance_unit == "mi":
            return f"{km / KM_PER_MILE:,.0f} mi"
        return f"{km:,.0f} km"

    # --- Single entries ---

    def create(self, data: FuelEntryCreate) -> FuelEntryDB:
        if self.repository.count() >= self.max_entries:
            raise EntryRuleError(self._full_message())
        entry = self.repository.add(FuelEntry(**self._checked_row(data)))
        logger.info("Created entry %s.", entry.id)
        return _to_api(entry)

    def get(self, entry_id: int) -> FuelEntryDB:
        return _to_api(self._get_or_raise(entry_id))

    def update(self, entry_id: int, data: FuelEntryUpdate) -> FuelEntryDB:
        entry = self._get_or_raise(entry_id)
        for field, value in self._checked_row(data, entry_id).items():
            setattr(entry, field, value)
        logger.info("Updated entry %s.", entry_id)
        return _to_api(entry)

    def delete(self, entry_id: int) -> None:
        self.repository.delete(self._get_or_raise(entry_id))
        logger.info("Deleted entry %s.", entry_id)

    def _checked_row(self, data: FuelEntryBase, entry_id: int | None = None) -> dict[str, Any]:
        """
        Column values for an entry, checked against the car's other odometer
        readings, with the distance worked out from the readings when it was
        left out.

        Readings must go up with the date. A distance is worked out once, when
        the entry is saved: editing or deleting another fill-up later does not
        change it.
        """
        problem = self._amount_problem(data)
        if problem:
            raise EntryRuleError(problem)
        row = _to_row(data)
        odometer = row["odometer"]
        if odometer is None:
            if row["distance"] is None:
                raise EntryRuleError("Enter the distance driven, or an odometer reading.")
            return row

        day = row["date"]
        before = self.repository.reading_before(day, entry_id)
        after = self.repository.reading_after(day, entry_id)
        if before is not None and odometer <= before.odometer:
            raise EntryRuleError(
                f"The odometer reading must be higher than {self._distance_text(before.odometer)}, "
                f"the reading on {before.date.isoformat()}."
            )
        if after is not None and odometer >= after.odometer:
            raise EntryRuleError(
                f"The odometer reading must be lower than {self._distance_text(after.odometer)}, "
                f"the reading on {after.date.isoformat()}."
            )

        if row["distance"] is None:
            if before is None:
                raise EntryRuleError(
                    "Enter the distance driven: there is no earlier odometer reading "
                    "to work it out from."
                )
            # Fill-ups logged between the two readings without one already
            # hold part of that distance: count it once.
            logged = self.repository.distance_since(before, day, entry_id)
            distance = round(odometer - before.odometer - logged, 1)
            if distance <= 0:
                raise EntryRuleError(
                    f"The fill-ups since the reading on {before.date.isoformat()} already add up "
                    f"to {self._distance_text(logged)}, more than this reading shows. "
                    "Enter the distance driven."
                )
            if distance > MAX_DISTANCE_KM:
                raise EntryRuleError(
                    f"That is {self._distance_text(distance)} since the reading on "
                    f"{before.date.isoformat()}, more than one tank can go: a fill-up "
                    "may be missing. Enter the distance driven."
                )
            row["distance"] = distance
        return row

    def _get_or_raise(self, entry_id: int) -> FuelEntry:
        entry = self.repository.get(entry_id)
        if entry is None:
            raise EntryNotFoundError(entry_id)
        return entry

    # --- Many entries ---

    def bulk_import(self, rows: list[dict[str, Any]]) -> BulkImportResult:
        """
        Validate each row on its own: valid rows are imported together, invalid
        rows are skipped and reported with their position and reason, so one bad
        line in a CSV file does not block the rest.

        Imported rows need their distance: an odometer reading is stored as
        given, without working out distances or checking it against other rows.
        Rows that would take the car past its limit are skipped too.
        """
        valid: list[FuelEntry] = []
        skipped: list[BulkImportSkipped] = []
        room = max(self.max_entries - self.repository.count(), 0)
        for index, row in enumerate(rows):
            try:
                data = FuelEntryCreate.model_validate(row)
            except ValidationError as exc:
                skipped.append(BulkImportSkipped(index=index, error=_validation_reason(exc)))
                continue
            if data.distance is None:
                skipped.append(BulkImportSkipped(index=index, error="Distance is required."))
                continue
            problem = self._amount_problem(data)
            if problem:
                skipped.append(BulkImportSkipped(index=index, error=problem))
                continue
            if len(valid) >= room:
                skipped.append(BulkImportSkipped(index=index, error=self._full_message()))
                continue
            valid.append(FuelEntry(**_to_row(data)))

        imported = self.repository.add_many(valid)
        logger.info("Bulk import: %d imported, %d skipped.", imported, len(skipped))
        return BulkImportResult(imported=imported, skipped=skipped)

    def delete_all(self) -> int:
        removed = self.repository.delete_all()
        logger.warning("Purged all entries (%d removed).", removed)
        return removed

    # --- Reading and statistics ---

    def list_all(self) -> list[FuelEntryDB]:
        """All of the car's entries, newest first (for the data export)."""
        return [_to_api(entry) for entry in self.repository.list()]

    def list_with_stats(self) -> EntryList:
        return EntryList(
            entries=[_to_api(entry) for entry in self.repository.list()],
            overall_stats=self._overall_stats(),
        )

    def detailed_stats(self) -> DetailedStats:
        return self._overall_stats(detailed=True)

    def _overall_stats(self, detailed: bool = False) -> Any:
        """
        Overall statistics from the database's sums per year, not from every
        entry loaded into Python. detailed: return DetailedStats, with the
        monthly and yearly stats as well.
        """
        monthly_totals = self.repository.totals_by_period(by_month=True)
        yearly_totals = self.repository.totals_by_period(by_month=False)
        monthly = [_to_period_stats(t) for t in monthly_totals]
        yearly = [_to_period_stats(t) for t in yearly_totals]
        overall = overall_stats_from_totals(
            total_amount=sum((t.total_amount for t in yearly_totals), Decimal(0)),
            total_distance=sum(t.total_distance for t in yearly_totals),
            total_cost=sum((t.total_cost for t in yearly_totals), Decimal(0)),
            entry_count=sum(t.count for t in yearly_totals),
            monthly_stats=monthly,
            yearly_stats=yearly,
        )
        if not detailed:
            return overall
        return DetailedStats(overall_stats=overall, monthly_stats=monthly, yearly_stats=yearly)

    # --- Export ---

    def export_csv(
        self, start_date: date | None = None, end_date: date | None = None
    ) -> str | None:
        """The entries in the range as CSV text, or None when there are none."""
        entries = self.repository.list(start_date=start_date, end_date=end_date)
        if not entries:
            return None
        return convert_entries_to_csv([_to_dict(entry) for entry in entries])
