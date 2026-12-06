# app/tables.py
"""
TankIQ Database Tables

SQLAlchemy ORM classes: each class maps to one database table, and each
attribute to one column. SQLAlchemy turns queries on these classes into the
SQL dialect of the configured database (SQLite today, PostgreSQL later), so no
other module writes database-specific SQL.

The Pydantic classes in app/models.py describe what the API accepts and
returns; these classes describe what is stored. Keeping them separate lets the
API and the storage evolve independently.

Schema changes are made with Alembic migrations (see migrations/), never by
editing a live database by hand.
"""

from datetime import date as date_type
from typing import Optional

from sqlalchemy import Date, Float, Integer, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Common base class; its metadata lists every table for Alembic."""


class FuelEntry(Base):
    """One fill-up."""

    __tablename__ = "fuel_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date_type] = mapped_column(Date, nullable=False, index=True)
    liters: Mapped[float] = mapped_column(Float, nullable=False)
    price_per_liter: Mapped[float] = mapped_column(Float, nullable=False)
    distance: Mapped[float] = mapped_column(Float, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    def __repr__(self) -> str:
        return f"FuelEntry(id={self.id}, date={self.date}, liters={self.liters})"
