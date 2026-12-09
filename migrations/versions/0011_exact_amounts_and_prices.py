"""exact amounts and prices

An entry's amount and price per unit become exact decimal numbers (NUMERIC)
instead of binary floating point (DOUBLE PRECISION). A float cannot hold most
decimal fractions exactly (39.23 is stored as 39.229999…), so totals could
round the wrong way and sums drift; NUMERIC stores 39.23 as written, like the
receipt. Distances and the odometer stay floats: they are measurements.

PostgreSQL converts each value to the shortest decimal that is the same float,
so 39.23 stays 39.23: no value changes. The column has no fixed scale, so
nothing is rounded either.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | Sequence[str] | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = ("amount", "price_per_unit")


def upgrade() -> None:
    with op.batch_alter_table("fuel_entries") as batch:
        for column in COLUMNS:
            batch.alter_column(
                column,
                type_=sa.Numeric(),
                existing_type=sa.Float(),
                existing_nullable=False,
                postgresql_using=f"{column}::numeric",
            )


def downgrade() -> None:
    with op.batch_alter_table("fuel_entries") as batch:
        for column in COLUMNS:
            batch.alter_column(
                column,
                type_=sa.Float(),
                existing_type=sa.Numeric(),
                existing_nullable=False,
                postgresql_using=f"{column}::double precision",
            )
