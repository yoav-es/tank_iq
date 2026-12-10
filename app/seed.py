# app/seed.py
"""
TankIQ seed data: the demo account, and optional accounts for development.

    python -m app.seed                  # create the demo account, reset its data
    python -m app.seed --dev-accounts   # also create dummy1 and dummy2 (empty)

The demo account ("demo") has two cars, a petrol one with about three years
of fill-ups and an electric one with a year of charges, so visitors see both
kinds. It is shared by every visitor who presses "Try the
demo" (when TANKIQ_DEMO_LOGIN is on). Visitors may add, edit and delete its
entries, so the original data is put back: when a visitor presses "Try the
demo" after nobody has for DEMO_IDLE_RESET (reset_demo_if_idle, from the sign-in
route), and once a day by the backend's daily jobs (app/daily.py), for a demo
that is never idle that long. This script does the same by hand. It can be run any
number of times: it never creates a second demo account and never touches
other users.

The demo account gets a random password that nobody knows: it is only
reachable through the demo sign-in, and its password cannot be changed.
"""

import argparse
import random
import secrets
import sys
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.auth import AuthService, _as_utc
from app.config import get_settings
from app.db import create_db_engine, create_session_factory, run_migrations
from app.energy import ELECTRIC
from app.models import VehicleSettings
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
DEMO_EV_NAME = "Electric car"
DEMO_EV_DAYS = 365
# A visitor who presses "Try the demo" this long after the last one did
# starts with the original data, not what earlier visitors changed
DEMO_IDLE_RESET = timedelta(minutes=30)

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
    days, 32-48 litres, fuel efficiency that dips in summer (air
    conditioning), and a price that drifts within a realistic range.
    """
    rng = random.Random(seed)
    start = today - timedelta(days=365 * DEMO_DATA_YEARS)
    rows: list[dict[str, Any]] = []
    day = today
    price = 7.0
    while day > start:
        amount = round(rng.uniform(32, 48), 2)
        summer = day.month in (6, 7, 8, 9)
        km_per_unit = rng.gauss(15.5 if summer else 16.8, 1.2)
        price = min(8.2, max(5.8, price + rng.uniform(-0.12, 0.12)))
        notes: str | None = rng.choice(DEMO_NOTES) if rng.random() < 0.15 else None
        rows.append(
            {
                "date": day.isoformat(),
                "amount": amount,
                "price_per_unit": round(price, 2),
                "distance": round(amount * km_per_unit, 1),
                "notes": notes,
            }
        )
        day -= timedelta(days=rng.randint(6, 13))
    rows.reverse()
    return rows


def demo_charges(today: date, seed: int = DEMO_DATA_SEED) -> list[dict[str, Any]]:
    """
    A year of believable charges ending today: one every 2-6 days, 18-45 kWh,
    6-7 km per kWh (a little less in summer, with the air conditioning on).
    Most are at home, at the night rate; about one in five is at a public fast
    charger, which costs three to four times as much.
    """
    rng = random.Random(seed)
    start = today - timedelta(days=DEMO_EV_DAYS)
    rows: list[dict[str, Any]] = []
    day = today
    while day > start:
        amount = round(rng.uniform(18, 45), 2)
        summer = day.month in (6, 7, 8, 9)
        km_per_unit = rng.gauss(6.1 if summer else 6.7, 0.35)
        public = rng.random() < 0.2
        price = rng.uniform(1.9, 2.6) if public else rng.uniform(0.6, 0.68)
        notes = "Fast charger" if public else None
        rows.append(
            {
                "date": day.isoformat(),
                "amount": amount,
                "price_per_unit": round(price, 2),
                "distance": round(amount * km_per_unit, 1),
                "notes": notes,
            }
        )
        day -= timedelta(days=rng.randint(2, 6))
    rows.reverse()
    return rows


def _import(entries: EntryService, rows: list[dict[str, Any]]) -> int:
    result = entries.bulk_import(rows)
    if result.skipped:  # the generator is wrong; fail loudly rather than seed half the data
        raise RuntimeError(f"Demo data rejected: {result.skipped[0].error}")
    return result.imported


def _auth_service(session: Session) -> AuthService:
    return AuthService(
        UserRepository(session),
        SessionRepository(session),
        session_lifetime=timedelta(days=get_settings().session_days),
    )


def reset_demo(session: Session, today: date | None = None) -> User:
    """
    Create the demo account if missing and put back its two cars and their
    data: the first car with the default units and the demo fill-ups, and an
    electric car with the demo charges. Cars visitors added are deleted.
    """
    users = UserRepository(session)
    demo = users.find_demo()
    if demo is None:
        demo = _auth_service(session).create_user(
            DEMO_USERNAME, DEMO_EMAIL, secrets.token_urlsafe(32)
        )
        demo.is_demo = True
        print(f"Created the demo account ({DEMO_USERNAME}).")

    today = today or date.today()
    vehicles = VehicleRepository(session, demo.id)
    # Empty the first car before resetting it: a visitor may have made it
    # electric, and a car's energy can only change while it has no entries
    first = vehicles.first()
    if first is not None:
        EntryService(FuelEntryRepository(session, demo.id, first.id)).delete_all()
    # Back to one car, the default one (deleting the others deletes their entries)
    cars = VehicleService(vehicles)
    car = cars.reset()
    fill_ups = _import(
        EntryService(FuelEntryRepository(session, demo.id, car.id)), demo_entries(today)
    )

    ev = cars.create(VehicleSettings(name=DEMO_EV_NAME, energy="electric"))
    charges = _import(
        EntryService(FuelEntryRepository(session, demo.id, ev.id), energy=ELECTRIC),
        demo_charges(today),
    )
    print(f"Reset the demo data ({fill_ups} fill-ups, {charges} charges).")
    return demo


def reset_demo_if_idle(session: Session, now: datetime | None = None) -> bool:
    """
    Put back the demo data if nobody has signed in to the demo for
    DEMO_IDLE_RESET; True if it was reset. Called just before a demo sign-in,
    which then marks the demo as used. The demo account's row stays locked
    until the sign-in is committed: of two visitors arriving at once, one
    resets and the other waits, then finds the demo just used.
    """
    demo = UserRepository(session).find_demo(lock=True)
    if demo is None:
        return False
    now = now or datetime.now(UTC)
    if now - _as_utc(demo.last_seen_at) < DEMO_IDLE_RESET:
        return False
    reset_demo(session)
    return True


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
