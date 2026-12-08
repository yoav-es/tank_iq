"""entries belong to vehicles

Every fuel entry belongs to one of its user's cars, so an account can have
more than one car.

The column is added in three steps, so no existing entry is left without a car:
    1. add vehicle_id, still optional;
    2. give every account that has entries but no car the default one (km,
       litres, km/L, shekels: what the app showed before vehicles existed),
       and link each entry to its user's first car;
    3. make it required, and point (vehicle_id, user_id) at (vehicles.id,
       vehicles.user_id): the database then refuses an entry linked to
       another user's car. Deleting a car deletes its entries.

Downgrading drops the link: entries of all of a user's cars are then one log.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | Sequence[str] | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. The column, still optional; the pair entries will point at
    with op.batch_alter_table("fuel_entries") as batch:
        batch.add_column(sa.Column("vehicle_id", sa.Integer(), nullable=True))
    with op.batch_alter_table("vehicles") as batch:
        batch.create_unique_constraint("uq_vehicles_id_user_id", ["id", "user_id"])

    # 2. A car for every account with entries, then each entry to its user's first car
    op.execute(
        "INSERT INTO vehicles"
        " (user_id, name, distance_unit, volume_unit, efficiency_unit, currency)"
        " SELECT DISTINCT user_id, 'My car', 'km', 'L', 'km_per_l', 'ILS' FROM fuel_entries"
        " WHERE user_id NOT IN (SELECT user_id FROM vehicles)"
    )
    op.execute(
        "UPDATE fuel_entries SET vehicle_id ="
        " (SELECT MIN(v.id) FROM vehicles v WHERE v.user_id = fuel_entries.user_id)"
    )

    # 3. Required, tied to a car of the same user, indexed by car and date
    with op.batch_alter_table("fuel_entries") as batch:
        batch.alter_column("vehicle_id", existing_type=sa.Integer(), nullable=False)
        batch.create_foreign_key(
            "fk_fuel_entries_vehicle_user",
            "vehicles",
            ["vehicle_id", "user_id"],
            ["id", "user_id"],
            ondelete="CASCADE",
        )
        batch.create_index("ix_fuel_entries_vehicle_id_date", ["vehicle_id", "date"])


def downgrade() -> None:
    with op.batch_alter_table("fuel_entries") as batch:
        batch.drop_index("ix_fuel_entries_vehicle_id_date")
        batch.drop_constraint("fk_fuel_entries_vehicle_user", type_="foreignkey")
        batch.drop_column("vehicle_id")
    with op.batch_alter_table("vehicles") as batch:
        batch.drop_constraint("uq_vehicles_id_user_id", type_="unique")
