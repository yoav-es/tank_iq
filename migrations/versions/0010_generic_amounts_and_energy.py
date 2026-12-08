"""generic amounts and energy

Cars run on fuel or electricity, so an entry's quantity is no longer always
litres. The columns get neutral names and the car says what they mean:

    fuel_entries.liters           -> amount          (litres or kWh)
    fuel_entries.price_per_liter  -> price_per_unit
    vehicles.volume_unit          -> amount_unit
    vehicles.energy (new)         -> fuel or electric; every existing car is fuel

Renaming keeps every value as it is: an existing car is a fuel car, and its
amounts are the litres they always were.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | Sequence[str] | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("fuel_entries") as batch:
        batch.alter_column("liters", new_column_name="amount", existing_type=sa.Float())
        batch.alter_column(
            "price_per_liter", new_column_name="price_per_unit", existing_type=sa.Float()
        )
    with op.batch_alter_table("vehicles") as batch:
        batch.alter_column(
            "volume_unit", new_column_name="amount_unit", existing_type=sa.String(length=10)
        )
        batch.add_column(
            sa.Column("energy", sa.String(length=10), nullable=False, server_default="fuel")
        )


def downgrade() -> None:
    # Electric cars' kWh would turn into litres: refuse rather than mislabel data
    bind = op.get_bind()
    if bind.execute(sa.text("SELECT 1 FROM vehicles WHERE energy <> 'fuel' LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade: there are electric cars, whose amounts are kWh.")
    with op.batch_alter_table("vehicles") as batch:
        batch.drop_column("energy")
        batch.alter_column(
            "amount_unit", new_column_name="volume_unit", existing_type=sa.String(length=10)
        )
    with op.batch_alter_table("fuel_entries") as batch:
        batch.alter_column(
            "price_per_unit", new_column_name="price_per_liter", existing_type=sa.Float()
        )
        batch.alter_column("amount", new_column_name="liters", existing_type=sa.Float())
