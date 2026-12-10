# app/repositories.py
"""
TankIQ Repositories

Pattern: Repository. All database access for fuel entries goes through
FuelEntryRepository, which offers collection-like methods (add, get, list,
delete) and hides how rows are queried. The rest of the code never builds a
query, so changing the database (e.g. SQLite -> PostgreSQL) or adding a filter
that every query must apply happens in this one place.

The fuel entry repository is scoped to one car of one user: it is created
with the signed-in user's id and the car's id, sets both on every entry it
adds and filters every query by both. Code above it cannot reach another
user's entries, or another car's, even by mistake. The vehicle repository is
scoped to the user in the same way.

The repository does not commit: the per-request session commits once at the
end (Unit of Work, see app/dependencies.py).
"""

import builtins
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import and_, delete, extract, func, or_, select
from sqlalchemy.orm import Session

from app.tables import AuthSession, FuelEntry, User, Vehicle


@dataclass(frozen=True)
class PeriodTotals:
    """Sums for one month or year, as returned by the database."""

    year: int
    month: int | None
    total_amount: Decimal  # exact: the sum of NUMERIC columns
    total_distance: float
    total_cost: Decimal
    count: int


class VehicleRepository:
    """Data access for one user's rows in the vehicles table (scoped like entries)."""

    def __init__(self, session: Session, user_id: int):
        self.session = session
        self.user_id = user_id

    def _owned(self):
        return Vehicle.user_id == self.user_id

    def list(self) -> Sequence[Vehicle]:
        """This user's cars, oldest first."""
        return self.session.scalars(select(Vehicle).where(self._owned()).order_by(Vehicle.id)).all()

    def first(self) -> Vehicle | None:
        """This user's oldest car (the one used when a request names none), or None."""
        query = select(Vehicle).where(self._owned()).order_by(Vehicle.id)
        return self.session.scalars(query).first()

    def get(self, vehicle_id: int) -> Vehicle | None:
        """This user's car with this id, or None (also when another user owns it)."""
        query = select(Vehicle).where(Vehicle.id == vehicle_id, self._owned())
        return self.session.scalars(query).first()

    def count(self) -> int:
        return self.session.scalar(select(func.count(Vehicle.id)).where(self._owned())) or 0

    def lock_owner(self) -> None:
        """
        Lock the owner's user row until the transaction ends (SELECT ... FOR
        UPDATE), so two requests cannot both find no car and both create one.
        PostgreSQL waits on the lock; SQLite ignores it, and needs none, since
        it allows one writer at a time.
        """
        self.session.execute(select(User.id).where(User.id == self.user_id).with_for_update())

    def has_entries(self, vehicle_id: int) -> bool:
        """Whether this user's car has any entries."""
        query = select(FuelEntry.id).where(
            FuelEntry.user_id == self.user_id, FuelEntry.vehicle_id == vehicle_id
        )
        return self.session.scalars(query.limit(1)).first() is not None

    def add(self, vehicle: Vehicle) -> Vehicle:
        """Stage a new vehicle for this user, so its id is assigned."""
        vehicle.user_id = self.user_id
        self.session.add(vehicle)
        self.session.flush()
        return vehicle

    def delete(self, vehicle: Vehicle) -> None:
        """Remove a car; the database deletes its entries with it."""
        self.session.delete(vehicle)
        self.session.flush()


class FuelEntryRepository:
    """Data access for the rows of one car of one user in the fuel_entries table."""

    def __init__(self, session: Session, user_id: int, vehicle_id: int):
        self.session = session
        self.user_id = user_id
        self.vehicle_id = vehicle_id

    def _owned(self):
        """The condition every query applies: entries of this user's car."""
        return and_(FuelEntry.user_id == self.user_id, FuelEntry.vehicle_id == self.vehicle_id)

    def _claim(self, entry: FuelEntry) -> None:
        entry.user_id = self.user_id
        entry.vehicle_id = self.vehicle_id

    def add(self, entry: FuelEntry) -> FuelEntry:
        """Stage a new entry for this car, so its id is assigned."""
        self._claim(entry)
        self.session.add(entry)
        self.session.flush()
        return entry

    def count(self) -> int:
        """How many entries this car has."""
        return self.session.scalar(select(func.count(FuelEntry.id)).where(self._owned())) or 0

    def add_many(self, entries: Iterable[FuelEntry]) -> int:
        """Stage several new entries for this car; returns how many."""
        entries = list(entries)
        for entry in entries:
            self._claim(entry)
        self.session.add_all(entries)
        self.session.flush()
        return len(entries)

    def get(self, entry_id: int) -> FuelEntry | None:
        """This car's entry with this id, or None (also another car's or user's)."""
        query = select(FuelEntry).where(FuelEntry.id == entry_id, self._owned())
        return self.session.scalars(query).first()

    def list(
        self, start_date: date | None = None, end_date: date | None = None
    ) -> Sequence[FuelEntry]:
        """This car's entries, newest first, optionally within a date range (inclusive)."""
        query = select(FuelEntry).where(self._owned())
        if start_date is not None:
            query = query.where(FuelEntry.date >= start_date)
        if end_date is not None:
            query = query.where(FuelEntry.date <= end_date)
        query = query.order_by(FuelEntry.date.desc(), FuelEntry.id.desc())
        return self.session.scalars(query).all()

    def reading_before(self, day: date, entry_id: int | None = None) -> FuelEntry | None:
        """
        This car's latest entry with an odometer reading before a fill-up on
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

    def distance_since(self, reading: FuelEntry, day: date, entry_id: int | None = None) -> float:
        """
        The distance already logged between `reading` and a fill-up on `day`:
        the fill-ups in between, which have no odometer reading (else they
        would be the latest reading). Same-day order follows reading_before.
        """
        after_reading = or_(
            FuelEntry.date > reading.date,
            and_(FuelEntry.date == reading.date, FuelEntry.id > reading.id),
        )
        before_day = FuelEntry.date < day
        query = select(func.coalesce(func.sum(FuelEntry.distance), 0.0)).where(
            self._owned(), after_reading
        )
        if entry_id is not None:
            before_day = or_(before_day, and_(FuelEntry.date == day, FuelEntry.id < entry_id))
            query = query.where(FuelEntry.id != entry_id)
        else:
            before_day = or_(before_day, FuelEntry.date == day)
        return float(self.session.scalar(query.where(before_day)))

    def reading_after(self, day: date, entry_id: int | None = None) -> FuelEntry | None:
        """This car's earliest entry with an odometer reading after a fill-up on `day`."""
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
        """Remove all of this car's entries; returns how many were removed."""
        result = self.session.execute(delete(FuelEntry).where(self._owned()))
        return result.rowcount

    def totals_by_period(self, by_month: bool) -> builtins.list[PeriodTotals]:
        """
        This car's sums per year, or per year and month, newest first.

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
                func.sum(FuelEntry.amount),
                func.sum(FuelEntry.distance),
                func.sum(FuelEntry.amount * FuelEntry.price_per_unit),
                func.count(FuelEntry.id),
            )
            .where(self._owned())
            .group_by(*group)
            .order_by(*(column.desc() for column in group))
        )

        totals = []
        for row in self.session.execute(query):
            if by_month:
                y, m, amount, distance, cost, count = row
            else:
                (y, amount, distance, cost, count), m = row, None
            totals.append(
                PeriodTotals(
                    year=int(y),
                    month=int(m) if m is not None else None,
                    total_amount=Decimal(amount or 0),
                    total_distance=float(distance or 0.0),
                    total_cost=Decimal(cost or 0),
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

    def find_demo(self, lock: bool = False) -> User | None:
        """The demo account, if there is one. lock: hold its row until the
        transaction ends (PostgreSQL; SQLite has one writer at a time anyway)."""
        query = select(User).where(User.is_demo.is_(True))
        if lock:
            query = query.with_for_update()
        return self.session.scalars(query).first()

    def delete(self, user: User) -> None:
        """Delete an account; the database deletes its cars, entries and sessions with it."""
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
