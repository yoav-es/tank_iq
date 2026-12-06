# app/repositories.py
"""
TankIQ Repositories

Pattern: Repository. All database access for fuel entries goes through
FuelEntryRepository, which offers collection-like methods (add, get, list,
delete) and hides how rows are queried. The rest of the code never builds a
query, so changing the database (e.g. SQLite -> PostgreSQL) or adding a filter
that every query must apply (e.g. the owning user, in a later step) happens in
this one place.

The repository does not commit: the per-request session commits once at the
end (Unit of Work, see app/dependencies.py).
"""

from dataclasses import dataclass
from datetime import date
from typing import Iterable, List, Optional, Sequence

from sqlalchemy import delete, extract, func, select
from sqlalchemy.orm import Session

from app.tables import FuelEntry


@dataclass(frozen=True)
class PeriodTotals:
    """Sums for one month or year, as returned by the database."""

    year: int
    month: Optional[int]
    total_liters: float
    total_distance: float
    total_cost: float
    count: int


class FuelEntryRepository:
    """Data access for the fuel_entries table."""

    def __init__(self, session: Session):
        self.session = session

    def add(self, entry: FuelEntry) -> FuelEntry:
        """Stage a new entry and send it to the database, so its id is assigned."""
        self.session.add(entry)
        self.session.flush()
        return entry

    def add_many(self, entries: Iterable[FuelEntry]) -> int:
        """Stage several new entries; returns how many."""
        entries = list(entries)
        self.session.add_all(entries)
        self.session.flush()
        return len(entries)

    def get(self, entry_id: int) -> Optional[FuelEntry]:
        """The entry with this id, or None."""
        return self.session.get(FuelEntry, entry_id)

    def list(
        self, start_date: Optional[date] = None, end_date: Optional[date] = None
    ) -> Sequence[FuelEntry]:
        """Entries, newest first, optionally limited to a date range (inclusive)."""
        query = select(FuelEntry)
        if start_date is not None:
            query = query.where(FuelEntry.date >= start_date)
        if end_date is not None:
            query = query.where(FuelEntry.date <= end_date)
        query = query.order_by(FuelEntry.date.desc(), FuelEntry.id.desc())
        return self.session.scalars(query).all()

    def delete(self, entry: FuelEntry) -> None:
        """Remove one entry."""
        self.session.delete(entry)
        self.session.flush()

    def delete_all(self) -> int:
        """Remove every entry; returns how many were removed."""
        result = self.session.execute(delete(FuelEntry))
        return result.rowcount

    def totals_by_period(self, by_month: bool) -> List[PeriodTotals]:
        """
        Sums per year, or per year and month, newest first.

        extract() is translated by SQLAlchemy into each database's own date
        function (strftime in SQLite, EXTRACT in PostgreSQL).
        """
        year = extract("year", FuelEntry.date).label("year")
        group = [year]
        if by_month:
            group.append(extract("month", FuelEntry.date).label("month"))

        query = (
            select(
                *group,
                func.sum(FuelEntry.liters),
                func.sum(FuelEntry.distance),
                func.sum(FuelEntry.liters * FuelEntry.price_per_liter),
                func.count(FuelEntry.id),
            )
            .group_by(*group)
            .order_by(*(column.desc() for column in group))
        )

        totals = []
        for row in self.session.execute(query):
            if by_month:
                y, m, liters, distance, cost, count = row
            else:
                (y, liters, distance, cost, count), m = row, None
            totals.append(
                PeriodTotals(
                    year=int(y),
                    month=int(m) if m is not None else None,
                    total_liters=liters or 0.0,
                    total_distance=distance or 0.0,
                    total_cost=cost or 0.0,
                    count=count,
                )
            )
        return totals
