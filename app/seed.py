# app/seed.py
"""
TankIQ seed data: the demo account, and optional accounts for development.

    python -m app.seed                  # create the demo account, reset its data
    python -m app.seed --dev-accounts   # also create dummy1 and dummy2 (empty)

The demo account ("demo") is shared by every visitor who presses "Try the
demo" (when TANKIQ_DEMO_LOGIN is on). Visitors may add, edit and delete its
entries, so this script is run once a day (the daily-jobs service in
docker-compose.yml) to put back the original data. It can be run any number of
times: it never creates a second demo account and never touches other users.

The demo account gets a random password that nobody knows: it is only
reachable through the demo sign-in, and its password cannot be changed.
"""

import argparse
import random
import secrets
import sys
from datetime import date, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.auth import AuthService
from app.config import get_settings
from app.db import create_db_engine, create_session_factory, run_migrations
from app.repositories import (
    FuelEntryRepository,
    SessionRepository,
    UserRepository,
    VehicleRepository,
)
from app.services import EntryService, VehicleService
from app.tables import User

DEMO_USERNAME = "demo"
DEMO_EMAIL = "demo@example.com"
DEV_USERNAMES = ("dummy1", "dummy2")

# Fixed seed: every reset produces the same entries (shifted to end today)
DEMO_DATA_SEED = 2024
DEMO_DATA_YEARS = 3

DEMO_NOTES = [
    "Highway trip",
    "Mostly city driving",
    "Holiday drive up north",
    "New tyres",
    "After service",
    "Air conditioning all week",
    "Traffic jams",
]


def demo_entries(today: date, seed: int = DEMO_DATA_SEED) -> list[dict[str, Any]]:
    """
    About three years of believable fill-ups ending today: one every 6-13
    days, 32-48 liters, fuel efficiency that dips in summer (air
    conditioning), and a price that drifts within a realistic range.
    """
    rng = random.Random(seed)
    start = today - timedelta(days=365 * DEMO_DATA_YEARS)
    rows: list[dict[str, Any]] = []
    day = today
    price = 7.0
    while day > start:
        liters = round(rng.uniform(32, 48), 2)
        summer = day.month in (6, 7, 8, 9)
        km_per_liter = rng.gauss(15.5 if summer else 16.8, 1.2)
        price = min(8.2, max(5.8, price + rng.uniform(-0.12, 0.12)))
        notes: str | None = rng.choice(DEMO_NOTES) if rng.random() < 0.15 else None
        rows.append(
            {
                "date": day.isoformat(),
                "liters": liters,
                "price_per_liter": round(price, 2),
                "distance": round(liters * km_per_liter, 1),
                "notes": notes,
            }
        )
        day -= timedelta(days=rng.randint(6, 13))
    rows.reverse()
    return rows


def _auth_service(session: Session) -> AuthService:
    return AuthService(
        UserRepository(session),
        SessionRepository(session),
        session_lifetime=timedelta(days=get_settings().session_days),
    )


def reset_demo(session: Session, today: date | None = None) -> User:
    """
    Create the demo account if missing, put it back to one car with the
    default units, and replace that car's entries with the demo data.
    """
    users = UserRepository(session)
    demo = users.find_demo()
    if demo is None:
        demo = _auth_service(session).create_user(
            DEMO_USERNAME, DEMO_EMAIL, secrets.token_urlsafe(32)
        )
        demo.is_demo = True
        print(f"Created the demo account ({DEMO_USERNAME}).")

    # Visitors may have added cars or changed the units: back to one car, the
    # default one (deleting the other cars deletes their entries)
    car = VehicleService(VehicleRepository(session, demo.id)).reset()
    entries = EntryService(FuelEntryRepository(session, demo.id, car.id))
    entries.delete_all()
    result = entries.bulk_import(demo_entries(today or date.today()))
    if result.skipped:  # the generator is wrong; fail loudly rather than seed half the data
        raise RuntimeError(f"Demo data rejected: {result.skipped[0].error}")
    print(f"Reset the demo data ({result.imported} entries).")
    return demo


def create_dev_accounts(session: Session) -> None:
    """Empty accounts for local development; existing ones are left alone."""
    auth = _auth_service(session)
    for username in DEV_USERNAMES:
        email = f"{username}@example.com"
        if UserRepository(session).exists(username, email):
            print(f"{username} already exists; left unchanged.")
            continue
        password = secrets.token_urlsafe(12)
        auth.create_user(username, email, password)
        print(f"Created {username} with password: {password}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.seed", description=__doc__.split("\n")[1])
    parser.add_argument(
        "--dev-accounts", action="store_true", help=f"also create {', '.join(DEV_USERNAMES)}"
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    try:
        if settings.auto_migrate:
            run_migrations(engine, settings.database_url)
        with create_session_factory(engine).begin() as session:
            reset_demo(session)
            if args.dev_accounts:
                create_dev_accounts(session)
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    sys.exit(main())
