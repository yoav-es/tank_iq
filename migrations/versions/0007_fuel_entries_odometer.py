"""fuel entries odometer

An optional odometer reading per fill-up. Existing entries have none, so
nothing about them changes.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | Sequence[str] | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("fuel_entries") as batch:
        batch.add_column(sa.Column("odometer", sa.Float(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("fuel_entries") as batch:
        batch.drop_column("odometer")
