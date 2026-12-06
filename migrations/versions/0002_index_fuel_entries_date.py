"""index fuel_entries.date

Entries are listed, filtered and grouped by date, so index it.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-06
"""

from typing import Sequence, Union

from alembic import op

revision: str = "0002"
down_revision: Union[str, Sequence[str], None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index("ix_fuel_entries_date", "fuel_entries", ["date"])


def downgrade() -> None:
    op.drop_index("ix_fuel_entries_date", table_name="fuel_entries")
