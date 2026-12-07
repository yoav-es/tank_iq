"""vehicles

A car per account, with the units and currency its numbers are shown in.
Entries keep being stored in km, litres and price per litre, so no data is
converted. Accounts get their vehicle (km, litres, km/L, shekels: how the app
showed everything until now) the first time the app asks for it.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | Sequence[str] | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "vehicles",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column("distance_unit", sa.String(length=10), nullable=False),
        sa.Column("volume_unit", sa.String(length=10), nullable=False),
        sa.Column("efficiency_unit", sa.String(length=16), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
    )
    op.create_index("ix_vehicles_user_id", "vehicles", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_vehicles_user_id", table_name="vehicles")
    op.drop_table("vehicles")
