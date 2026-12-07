# app/repositories.py
"""
TankIQ Repositories

Pattern: Repository. All database access for fuel entries goes through
FuelEntryRepository, which offers collection-like methods (add, get, list,
delete) and hides how rows are queried. The rest of the code never builds a
query, so changing the database (e.g. SQLite -> PostgreSQL) or adding a filter
that every query must apply happens in this one place.

The fuel entry repository is scoped to one user: it is created with the
signed-in user's id, sets it on every entry it adds and filters every query
by it. Code above it cannot reach another user's entries, even by mistake.

The repository does not commit: the per-request session commits once at the
end (Unit of Work, see app/dependencies.py).
"""

import builtins
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import and_, delete, extract, func, or_, select
from sqlalchemy.orm import Session

from app.tables import AuthSession, FuelEntry, User, Vehicle


@dataclass(frozen=True)
class PeriodTotals:
    """Sums for one month or year, as returned by the database."""

    year: int
    month: int | None
    total_liters: float
    total_distance: float
    total_cost: float
    count: int


class VehicleRepository:
    """Data access for one user's rows in the vehicles table (scoped like entries)."""

    def __init__(self, session: Session, user_id: int):
        self.session = session
        self.user_id = user_id

    def get(self) -> Vehicle | None:
        """This user's vehicle (the first, while there is one per account), or None."""
        query = select(Vehicle).where(Vehicle.user_id == self.user_id).order_by(Vehicle.id)
        return self.session.scalars(query).first()

    def add(self, vehicle: Vehicle) -> Vehicle:
        """Stage a new vehicle for this user, so its id is assigned."""
        vehicle.user_id = self.user_id
        self.session.add(vehicle)
        self.session.flush()
        return vehicle


class FuelEntryRepository:
    """Data access for one user's rows in the fuel_entries table."""

    def __init__(self, session: Session, user_id: int):
        self.session = session
        self.user_id = user_id

    def _owned(self):
        """The condition every query applies: entries of this repository's user."""
        return FuelEntry.user_id == self.user_id

    def add(self, entry: FuelEntry) -> FuelEntry:
        """Stage a new entry for this user, so its id is assigned."""
        entry.user_id = self.user_id
        self.session.add(entry)
        self.session.flush()
        return entry

    def add_many(self, entries: Iterable[FuelEntry]) -> int:
        """Stage several new entries for this user; returns how many."""
        entries = list(entries)
        for entry in entries:
            entry.user_id = self.user_id
        self.session.add_all(entries)
        self.session.flush()
        return len(entries)

    def get(self, entry_id: int) -> FuelEntry | None:
        """This user's entry with this id, or None (also when another user owns it)."""
        query = select(FuelEntry).where(FuelEntry.id == entry_id, self._owned())
        return self.session.scalars(query).first()

    def list(
        self, start_date: date | None = None, end_date: date | None = None
    ) -> Sequence[FuelEntry]:
        """This user's entries, newest first, optionally within a date range (inclusive)."""
        query = select(FuelEntry).where(self._owned())
        if start_date is not None:
            query = query.where(FuelEntry.date >= start_date)
        if end_date is not None:
            query = query.where(FuelEntry.date <= end_date)
        query = query.order_by(FuelEntry.date.desc(), FuelEntry.id.desc())
        return self.session.scalars(query).all()

    def reading_before(self, day: date, entry_id: int | None = None) -> FuelEntry | None:
        """
        This user's latest entry with an odometer reading before a fill-up on
        `day`. Fill-ups on the same day count as earlier when their id is lower
        (or always, for a new fill-up, which has no id yet). The entry itself
        never counts, also when its date is being changed.
        """
        same_day = FuelEntry.date == day
        query = select(FuelEntry).where(self._owned(), FuelEntry.odometer.is_not(None))
        if entry_id is not None:
            same_day = and_(same_day, FuelEntry.id < entry_id)
            query = query.where(FuelEntry.id != entry_id)
        query = query.where(or_(FuelEntry.date < day, same_day)).order_by(
            FuelEntry.date.desc(), FuelEntry.id.desc()
        )
        return self.session.scalars(query).first()

    def reading_after(self, day: date, entry_id: int | None = None) -> FuelEntry | None:
        """This user's earliest entry with an odometer reading after a fill-up on `day`."""
        later = FuelEntry.date > day
        query = select(FuelEntry).where(self._owned(), FuelEntry.odometer.is_not(None))
        if entry_id is not None:
            later = or_(later, and_(FuelEntry.date == day, FuelEntry.id > entry_id))
            query = query.where(FuelEntry.id != entry_id)
        query = query.where(later).order_by(FuelEntry.date, FuelEntry.id)
        return self.session.scalars(query).first()

    def delete(self, entry: FuelEntry) -> None:
        """Remove one entry."""
        self.session.delete(entry)
        self.session.flush()

    def delete_all(self) -> int:
        """Remove all of this user's entries; returns how many were removed."""
        result = self.session.execute(delete(FuelEntry).where(self._owned()))
        return result.rowcount

    def totals_by_period(self, by_month: bool) -> builtins.list[PeriodTotals]:
        """
        This user's sums per year, or per year and month, newest first.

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
            .where(self._owned())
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


class UserRepository:
    """Data access for the users table."""

    def __init__(self, session: Session):
        self.session = session

    def add(self, user: User) -> User:
        self.session.add(user)
        self.session.flush()
        return user

    def get(self, user_id: int) -> User | None:
        return self.session.get(User, user_id)

    def find_by_login(self, login: str) -> User | None:
        """The user whose username or email is `login` (already in lower case)."""
        query = select(User).where(or_(User.username == login, User.email == login))
        return self.session.scalars(query).first()

    def find_demo(self) -> User | None:
        """The demo account, if there is one."""
        return self.session.scalars(select(User).where(User.is_demo.is_(True))).first()

    def delete(self, user: User) -> None:
        """Delete an account; the database deletes its entries and sessions with it."""
        self.session.delete(user)
        self.session.flush()

    def delete_inactive(self, last_seen_before: datetime) -> int:
        """
        Delete accounts not used since the given time (never the demo account);
        their entries and sessions go with them. Returns how many.
        """
        result = self.session.execute(
            delete(User).where(User.last_seen_at < last_seen_before, User.is_demo.is_(False))
        )
        return result.rowcount

    def exists(self, username: str, email: str) -> bool:
        """Whether the username or the email is already taken."""
        query = select(User.id).where(or_(User.username == username, User.email == email))
        return self.session.scalars(query).first() is not None


class SessionRepository:
    """Data access for the sessions table (signed-in browsers)."""

    def __init__(self, session: Session):
        self.session = session

    def add(self, auth_session: AuthSession) -> AuthSession:
        self.session.add(auth_session)
        self.session.flush()
        return auth_session

    def find_by_token_hash(self, token_hash: str) -> AuthSession | None:
        query = select(AuthSession).where(AuthSession.token_hash == token_hash)
        return self.session.scalars(query).first()

    def delete(self, auth_session: AuthSession) -> None:
        self.session.delete(auth_session)
        self.session.flush()

    def delete_for_user(self, user_id: int) -> int:
        """Sign a user out everywhere; returns how many sessions were removed."""
        result = self.session.execute(delete(AuthSession).where(AuthSession.user_id == user_id))
        return result.rowcount

    def delete_for_user_except(self, user_id: int, keep_token_hash: str) -> int:
        """Sign a user out everywhere except one session; returns how many were removed."""
        result = self.session.execute(
            delete(AuthSession).where(
                AuthSession.user_id == user_id, AuthSession.token_hash != keep_token_hash
            )
        )
        return result.rowcount

    def delete_expired(self, now: datetime) -> int:
        """Remove sessions that have expired; returns how many."""
        result = self.session.execute(delete(AuthSession).where(AuthSession.expires_at <= now))
        return result.rowcount
