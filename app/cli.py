# app/cli.py
"""
TankIQ command line: account management (there is no public sign-up).

    python -m app.cli create-user --username alice --email alice@example.com

The password is asked for twice without being shown. For scripts, pass
--password-stdin and send it on standard input instead.

With Docker:
    docker compose exec backend python -m app.cli create-user --username alice --email ...
"""

import argparse
import getpass
import sys
from datetime import timedelta
from typing import List, Optional

from app.auth import AccountError, AuthService
from app.config import get_settings
from app.db import create_db_engine, create_session_factory, run_migrations
from app.repositories import SessionRepository, UserRepository


def _read_password(from_stdin: bool) -> str:
    if from_stdin:
        return sys.stdin.readline().rstrip("\r\n")
    password = getpass.getpass("Password: ")
    if getpass.getpass("Repeat password: ") != password:
        raise AccountError("The passwords do not match.")
    return password


def create_user(username: str, email: str, password_stdin: bool) -> int:
    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    if settings.auto_migrate:
        run_migrations(engine, settings.database_url)
    session_factory = create_session_factory(engine)
    try:
        password = _read_password(password_stdin)
        with session_factory.begin() as session:
            auth = AuthService(
                UserRepository(session),
                SessionRepository(session),
                session_lifetime=timedelta(days=settings.session_days),
            )
            user = auth.create_user(username, email, password)
            print(f"Created user {user.username} (id {user.id}).")
        return 0
    except AccountError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description=__doc__.split("\n")[1])
    commands = parser.add_subparsers(dest="command", required=True)

    create = commands.add_parser("create-user", help="create an account")
    create.add_argument("--username", required=True)
    create.add_argument("--email", required=True)
    create.add_argument(
        "--password-stdin", action="store_true", help="read the password from standard input"
    )

    args = parser.parse_args(argv)
    if args.command == "create-user":
        return create_user(args.username, args.email, args.password_stdin)
    return 2


if __name__ == "__main__":
    sys.exit(main())
