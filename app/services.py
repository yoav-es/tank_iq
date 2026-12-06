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
from typing import Any, Dict, List, Optional, Sequence

from pydantic import ValidationError

from app.models import (
    BulkImportResult,
    BulkImportSkipped,
    DetailedStats,
    EntryList,
    FuelEntryBase,
    FuelEntryCreate,
    FuelEntryDB,
    FuelEntryUpdate,
    OverallStats,
    TimePeriodStats,
)
from app.repositories import FuelEntryRepository, PeriodTotals
from app.tables import FuelEntry
from app.utils import calculate_entry_stats, convert_entries_to_csv, get_overall_stats

logger = logging.getLogger(__name__)


class EntryNotFoundError(Exception):
    """The requested entry does not exist (reported to clients as 404)."""

    def __init__(self, entry_id: int):
        super().__init__(f"Entry {entry_id} not found")
        self.entry_id = entry_id


# --- Conversions between storage (ORM) and API (Pydantic) shapes ---


def _to_row(data: FuelEntryBase) -> Dict[str, Any]:
    """Column values for a validated entry (the API sends dates as YYYY-MM-DD text)."""
    return {
        "date": date.fromisoformat(data.date),
        "liters": data.liters,
        "price_per_liter": data.price_per_liter,
        "distance": data.distance,
        "notes": data.notes,
    }


def _to_dict(entry: FuelEntry) -> Dict[str, Any]:
    """Plain values of a stored entry, with the date as YYYY-MM-DD text."""
    return {
        "id": entry.id,
        "date": entry.date.isoformat(),
        "liters": entry.liters,
        "price_per_liter": entry.price_per_liter,
        "distance": entry.distance,
        "notes": entry.notes,
    }


def _to_api(entry: FuelEntry) -> FuelEntryDB:
    """A stored entry plus its calculated fields (total cost, km/L)."""
    stats = calculate_entry_stats(entry.liters, entry.price_per_liter, entry.distance)
    return FuelEntryDB.model_validate({**_to_dict(entry), **stats})


def _to_period_stats(totals: PeriodTotals) -> TimePeriodStats:
    """Database sums for a period, with averages and a label like 2024 or 2024-11."""
    label = f"{totals.year:04d}"
    if totals.month is not None:
        label += f"-{totals.month:02d}"
    liters = totals.total_liters
    return TimePeriodStats(
        period_label=label,
        total_liters=round(liters, 2),
        total_cost=round(totals.total_cost, 2),
        total_distance=round(totals.total_distance, 2),
        count=totals.count,
        average_km_per_liter=round(totals.total_distance / liters, 2) if liters else 0.0,
        average_cost_per_liter=round(totals.total_cost / liters, 2) if liters else 0.0,
    )


def _validation_reason(exc: ValidationError) -> str:
    """The validation messages of one rejected row, joined into one readable line."""
    return "; ".join(err["msg"].removeprefix("Value error, ") for err in exc.errors())


class EntryService:
    """Use cases for fuel entries."""

    def __init__(self, repository: FuelEntryRepository):
        self.repository = repository

    # --- Single entries ---

    def create(self, data: FuelEntryCreate) -> FuelEntryDB:
        entry = self.repository.add(FuelEntry(**_to_row(data)))
        logger.info("Created entry %s.", entry.id)
        return _to_api(entry)

    def get(self, entry_id: int) -> FuelEntryDB:
        return _to_api(self._get_or_raise(entry_id))

    def update(self, entry_id: int, data: FuelEntryUpdate) -> FuelEntryDB:
        entry = self._get_or_raise(entry_id)
        for field, value in _to_row(data).items():
            setattr(entry, field, value)
        logger.info("Updated entry %s.", entry_id)
        return _to_api(entry)

    def delete(self, entry_id: int) -> None:
        self.repository.delete(self._get_or_raise(entry_id))
        logger.info("Deleted entry %s.", entry_id)

    def _get_or_raise(self, entry_id: int) -> FuelEntry:
        entry = self.repository.get(entry_id)
        if entry is None:
            raise EntryNotFoundError(entry_id)
        return entry

    # --- Many entries ---

    def bulk_import(self, rows: List[Dict[str, Any]]) -> BulkImportResult:
        """
        Validate each row on its own: valid rows are imported together, invalid
        rows are skipped and reported with their position and reason, so one bad
        line in a CSV file does not block the rest.
        """
        valid: List[FuelEntry] = []
        skipped: List[BulkImportSkipped] = []
        for index, row in enumerate(rows):
            try:
                valid.append(FuelEntry(**_to_row(FuelEntryCreate.model_validate(row))))
            except ValidationError as exc:
                skipped.append(BulkImportSkipped(index=index, error=_validation_reason(exc)))

        imported = self.repository.add_many(valid)
        logger.info("Bulk import: %d imported, %d skipped.", imported, len(skipped))
        return BulkImportResult(imported=imported, skipped=skipped)

    def delete_all(self) -> int:
        removed = self.repository.delete_all()
        logger.warning("Purged all entries (%d removed).", removed)
        return removed

    # --- Reading and statistics ---

    def list_all(self) -> List[FuelEntryDB]:
        """All of the user's entries, newest first (for the data export)."""
        return [_to_api(entry) for entry in self.repository.list()]

    def list_with_stats(self) -> EntryList:
        entries = self.repository.list()
        return EntryList(
            entries=[_to_api(entry) for entry in entries],
            overall_stats=self._overall_stats(entries),
        )

    def detailed_stats(self) -> DetailedStats:
        monthly, yearly = self._period_stats()
        return DetailedStats(
            overall_stats=self._overall_stats(self.repository.list(), monthly, yearly),
            monthly_stats=monthly,
            yearly_stats=yearly,
        )

    def _period_stats(self):
        monthly = [_to_period_stats(t) for t in self.repository.totals_by_period(by_month=True)]
        yearly = [_to_period_stats(t) for t in self.repository.totals_by_period(by_month=False)]
        return monthly, yearly

    def _overall_stats(
        self,
        entries: Sequence[FuelEntry],
        monthly: Optional[List[TimePeriodStats]] = None,
        yearly: Optional[List[TimePeriodStats]] = None,
    ) -> OverallStats:
        if monthly is None or yearly is None:
            monthly, yearly = self._period_stats()
        return get_overall_stats(
            [_to_dict(entry) for entry in entries], monthly_stats=monthly, yearly_stats=yearly
        )

    # --- Export ---

    def export_csv(
        self, start_date: Optional[date] = None, end_date: Optional[date] = None
    ) -> Optional[str]:
        """The entries in the range as CSV text, or None when there are none."""
        entries = self.repository.list(start_date=start_date, end_date=end_date)
        if not entries:
            return None
        return convert_entries_to_csv([_to_dict(entry) for entry in entries])
