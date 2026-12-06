"""entries owned by users

Every fuel entry belongs to one user and is deleted with the account.

Existing entries are given to the first account. A database with entries but
no account at all (e.g. one from before sign-in existed) gets an "unclaimed"
owner that cannot sign in (its password hash is not a valid hash), so no data
is lost; the entries can be moved to a real account later.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-06
"""

from datetime import datetime, timezone
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: Union[str, Sequence[str], None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

users = sa.table(
    "users",
    sa.column("id", sa.Integer),
    sa.column("username", sa.String),
    sa.column("email", sa.String),
    sa.column("password_hash", sa.String),
    sa.column("created_at", sa.DateTime(timezone=True)),
)


def _owner_for_existing_entries(bind) -> int:
    owner = bind.execute(sa.select(users.c.id).order_by(users.c.id).limit(1)).scalar()
    if owner is None:
        owner = bind.execute(
            users.insert()
            .values(
                username="unclaimed",
                email="unclaimed@invalid.invalid",
                password_hash="!",  # not a valid hash: nobody can sign in as this user
                created_at=datetime.now(timezone.utc),
            )
            .returning(users.c.id)
        ).scalar()
    return owner


def upgrade() -> None:
    bind = op.get_bind()

    # 1. Add the column, still optional, and give existing entries an owner
    with op.batch_alter_table("fuel_entries") as batch:
        batch.add_column(sa.Column("user_id", sa.Integer(), nullable=True))
    if bind.execute(sa.text("SELECT 1 FROM fuel_entries LIMIT 1")).first() is not None:
        bind.execute(
            sa.text("UPDATE fuel_entries SET user_id = :owner"),
            {"owner": _owner_for_existing_entries(bind)},
        )

    # 2. Make it required and link it to users; index by owner and date
    with op.batch_alter_table("fuel_entries") as batch:
        batch.alter_column("user_id", existing_type=sa.Integer(), nullable=False)
        batch.create_foreign_key(
            "fk_fuel_entries_user_id_users", "users", ["user_id"], ["id"], ondelete="CASCADE"
        )
        batch.drop_index("ix_fuel_entries_date")
        batch.create_index("ix_fuel_entries_user_id_date", ["user_id", "date"])


def downgrade() -> None:
    with op.batch_alter_table("fuel_entries") as batch:
        batch.drop_index("ix_fuel_entries_user_id_date")
        batch.create_index("ix_fuel_entries_date", ["date"])
        batch.drop_constraint("fk_fuel_entries_user_id_users", type_="foreignkey")
        batch.drop_column("user_id")
