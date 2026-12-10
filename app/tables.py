# app/tables.py
"""
TankIQ Database Tables

SQLAlchemy ORM classes: each class maps to one database table, and each
attribute to one column. SQLAlchemy turns queries on these classes into the
SQL dialect of the configured database (PostgreSQL in Docker, SQLite for local
development and tests), so no
other module writes database-specific SQL.

The Pydantic classes in app/models.py describe what the API accepts and
returns; these classes describe what is stored. Keeping them separate lets the
API and the storage evolve independently.

Schema changes are made with Alembic migrations (see migrations/), never by
editing a live database by hand.
"""

from datetime import date as date_type
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    false,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Common base class; its metadata lists every table for Alembic."""


class FuelEntry(Base):
    """
    One fill-up or charge of one of a user's cars (deleted with the car, and with the account).

    The car is named by (vehicle_id, user_id) together, and that pair must be
    a car of this user: the database itself refuses an entry linked to
    another user's car, whatever the code above it does.
    """

    __tablename__ = "fuel_entries"
    __table_args__ = (
        # The user's entries (account export, account deletion)
        Index("ix_fuel_entries_user_id_date", "user_id", "date"),
        # Every other query asks for one car's entries ordered or filtered by date
        Index("ix_fuel_entries_vehicle_id_date", "vehicle_id", "date"),
        ForeignKeyConstraint(
            ["vehicle_id", "user_id"],
            ["vehicles.id", "vehicles.user_id"],
            ondelete="CASCADE",
            name="fk_fuel_entries_vehicle_user",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE", name="fk_fuel_entries_user_id_users"),
        nullable=False,
    )
    vehicle_id: Mapped[int] = mapped_column(Integer, nullable=False)
    date: Mapped[date_type] = mapped_column(Date, nullable=False)
    # In the car's base unit: litres for a fuel car, kWh for an electric one.
    # Exact decimals (NUMERIC), as printed on the receipt: money and the amount
    # it is charged for must not pick up float errors (39.23 as 39.229999...).
    # Distances and the odometer are measurements: floats suit them.
    amount: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
    price_per_unit: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
    distance: Mapped[float] = mapped_column(Float, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    odometer: Mapped[float | None] = mapped_column(Float, nullable=True)

    def __repr__(self) -> str:
        return (
            f"FuelEntry(id={self.id}, user_id={self.user_id}, "
            f"vehicle_id={self.vehicle_id}, date={self.date})"
        )


class User(Base):
    """
    An account. There is no public sign-up: accounts are created with
    `python -m app.cli create-user`.

    Username and email are stored in lower case, so signing in ignores case.
    Only a hash of the password is stored (Argon2id, see app/auth.py).
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    email: Mapped[str] = mapped_column(String(254), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Last sign-in or use (updated at most once a day). Accounts unused for
    # TANKIQ_INACTIVE_ACCOUNT_DAYS are deleted (python -m app.maintenance).
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # The shared demo account (see app/seed.py): reached through the "Try the
    # demo" button, its data is put back after 30 idle minutes and daily, it
    # cannot scan photos, and it cannot change its password or be deleted, so
    # no visitor can lock others out.
    is_demo: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )

    def __repr__(self) -> str:
        return f"User(id={self.id}, username={self.username!r})"


class AuthSession(Base):
    """
    A signed-in browser. The browser holds a random token in a cookie; only
    its SHA-256 hash is stored, so a copy of this table cannot be used to
    sign in. Deleting the row signs that browser out immediately.
    """

    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )


class Vehicle(Base):
    """
    A user's car: what it runs on, and how its numbers are shown and entered
    (units and currency).

    `energy` (fuel or electric, see app/energy.py) says what its entries'
    amounts are: litres or kWh. It cannot change once the car has entries.
    Entries are stored in kilometres and that base unit; the display units
    only say how to show them (the app converts at the screen), so changing
    them never rewrites data. The currency is a label: amounts
    are not converted. An account has one or more; its entries belong to one each.
    """

    __tablename__ = "vehicles"
    # (id, user_id) is unique anyway (id is): this names the pair so entries
    # can point at it, which ties each entry's car to the entry's own user.
    __table_args__ = (UniqueConstraint("id", "user_id", name="uq_vehicles_id_user_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    energy: Mapped[str] = mapped_column(
        String(10), nullable=False, default="fuel", server_default="fuel"
    )  # fuel, electric
    distance_unit: Mapped[str] = mapped_column(String(10), nullable=False)  # km, mi
    amount_unit: Mapped[str] = mapped_column(String(10), nullable=False)  # L, gal_us, gal_uk, kWh
    # km_per_l, l_per_100km, mpg_us, mpg_uk, kwh_per_100km, km_per_kwh, mi_per_kwh
    efficiency_unit: Mapped[str] = mapped_column(String(16), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)  # ISO 4217, e.g. ILS

    def __repr__(self) -> str:
        return f"Vehicle(id={self.id}, user_id={self.user_id}, name={self.name!r})"
