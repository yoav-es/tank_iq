# app/auth.py
"""
TankIQ Authentication

Accounts, passwords and server-side sessions.

How signing in works:
    1. The browser sends a username (or email) and password to /auth/login.
    2. The password is checked against its stored Argon2id hash.
    3. A random token is created and sent back in an HttpOnly cookie; only its
       SHA-256 hash is stored in the sessions table.
    4. Later requests send the cookie; the token is hashed and looked up to
       find the user (get_current_user in app/dependencies.py).
    5. Signing out deletes the session row, which ends it immediately.

Why these choices:
    - Argon2id is deliberately slow and memory-hard, so guessing passwords from
      a leaked database is expensive. It is the algorithm OWASP recommends.
    - The token has 256 random bits, so it cannot be guessed; storing only its
      hash means a copy of the database cannot be used to sign in.
    - Server-side sessions can be ended at any time (sign out, password change),
      unlike self-contained tokens (JWT) that stay valid until they expire.
"""

import hashlib
import logging
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import cache
from typing import Callable, Optional

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.repositories import SessionRepository, UserRepository
from app.tables import AuthSession, User

logger = logging.getLogger(__name__)

# Argon2id with the parameters recommended by RFC 9106 (argon2-cffi defaults)
_hasher = PasswordHasher()

USERNAME_PATTERN = re.compile(r"^[a-z0-9_.-]{3,32}$")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_EMAIL_LENGTH = 254
# Long passphrases are encouraged; the upper bound only stops absurd inputs
# from tying up the server while they are hashed.
MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128

# A session is extended when it is used, at most once per this interval, so
# active users stay signed in without a database write on every request.
SESSION_REFRESH_INTERVAL = timedelta(days=1)


class InvalidCredentialsError(Exception):
    """Wrong username/email or password (deliberately not saying which)."""


class NotAuthenticatedError(Exception):
    """No valid session: missing, unknown or expired cookie."""


class AccountError(ValueError):
    """An account cannot be created or changed with the given values."""


class PasswordConfirmationError(Exception):
    """
    The password typed to confirm a sensitive action (changing the password,
    deleting the account or all entries) is wrong. Reported as 403, not 401:
    the user is still signed in, only this action is refused.
    """


class DemoAccountError(Exception):
    """The action is not available for the shared demo account."""


@dataclass(frozen=True)
class NewSession:
    """A session just started: the token for the cookie, and when it expires."""

    token: str
    expires_at: datetime


@dataclass(frozen=True)
class ActiveSession:
    """The signed-in user, and the session's expiry (changed if it was extended)."""

    user: User
    expires_at: datetime
    extended: bool


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(moment: datetime) -> datetime:
    """SQLite returns datetimes without a time zone; they are stored in UTC."""
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def hash_token(token: str) -> str:
    """SHA-256 of a session token. A fast hash is right here: the token is random."""
    return hashlib.sha256(token.encode()).hexdigest()


@cache
def _dummy_hash() -> str:
    """A hash to check against when the user does not exist (see authenticate)."""
    return _hasher.hash(secrets.token_urlsafe(16))


class AuthService:
    """Use cases for accounts and sessions."""

    def __init__(
        self,
        users: UserRepository,
        sessions: SessionRepository,
        session_lifetime: timedelta,
        clock: Callable[[], datetime] = utc_now,
    ):
        self.users = users
        self.sessions = sessions
        self.session_lifetime = session_lifetime
        # The clock is a parameter so tests can move time forward
        self.clock = clock

    # --- Accounts ---

    def create_user(self, username: str, email: str, password: str) -> User:
        """Create an account; raises AccountError when a value is not acceptable."""
        username = username.strip().lower()
        if not USERNAME_PATTERN.match(username):
            raise AccountError(
                "Username must be 3-32 characters: letters, digits, dot, dash or underscore."
            )
        email = _normalize_email(email)
        _check_password_rules(password)
        if self.users.exists(username, email):
            raise AccountError("Username or email is already in use.")

        now = self.clock()
        user = self.users.add(
            User(
                username=username,
                email=email,
                password_hash=_hasher.hash(password),
                created_at=now,
                last_seen_at=now,
            )
        )
        logger.info("Created user %s.", user.id)
        return user

    def authenticate(self, login: str, password: str) -> User:
        """
        The user with this username or email and password; raises
        InvalidCredentialsError otherwise.

        An unknown user takes as long as a wrong password (a dummy hash is
        checked), so response times do not reveal which accounts exist.
        """
        user = self.users.find_by_login(login.strip().lower())
        if user is None or len(password) > MAX_PASSWORD_LENGTH:
            _verify(_dummy_hash(), password[:MAX_PASSWORD_LENGTH])
            raise InvalidCredentialsError()
        if not _verify(user.password_hash, password):
            raise InvalidCredentialsError()
        # Upgrade the stored hash if the hashing parameters have been raised since
        if _hasher.check_needs_rehash(user.password_hash):
            user.password_hash = _hasher.hash(password)
        return user

    def confirm_password(self, user: User, password: str) -> None:
        """
        Ask for the password again before a sensitive action, so a browser
        left signed in cannot be used to wipe or take over the account.
        Raises PasswordConfirmationError when it is wrong.
        """
        if len(password) > MAX_PASSWORD_LENGTH or not _verify(user.password_hash, password):
            raise PasswordConfirmationError()

    def change_password(
        self, user: User, current_password: str, new_password: str, current_token: str
    ) -> None:
        """
        Set a new password and sign out every other browser, which may have
        been signed in by someone who knew the old password. The browser
        making the change stays signed in.
        """
        if user.is_demo:
            raise DemoAccountError()
        self.confirm_password(user, current_password)
        _check_password_rules(new_password)
        user.password_hash = _hasher.hash(new_password)
        ended = self.sessions.delete_for_user_except(user.id, hash_token(current_token))
        logger.info("User %s changed password; %d other sessions ended.", user.id, ended)

    def change_email(self, user: User, password: str, new_email: str) -> None:
        """Change the email address (the password is required)."""
        if user.is_demo:
            raise DemoAccountError()
        self.confirm_password(user, password)
        email = _normalize_email(new_email)
        # Usernames cannot contain "@", so this finds only an account with this email
        owner = self.users.find_by_login(email)
        if owner is not None and owner.id != user.id:
            raise AccountError("This email address is already in use.")
        user.email = email
        logger.info("User %s changed email.", user.id)

    def delete_inactive_accounts(self, inactive_for: timedelta) -> int:
        """
        Delete accounts nobody has used for `inactive_for` (storage limitation:
        data is not kept longer than needed). Returns how many were deleted.
        """
        deleted = self.users.delete_inactive(self.clock() - inactive_for)
        if deleted:
            logger.info("Deleted %d inactive accounts.", deleted)
        return deleted

    def delete_account(self, user: User, password: str) -> None:
        """Delete the account with all its entries and sessions."""
        if user.is_demo:
            raise DemoAccountError()
        self.confirm_password(user, password)
        self.users.delete(user)
        logger.info("User %s deleted their account.", user.id)

    # --- Sessions ---

    def start_session(self, user: User) -> NewSession:
        """
        Sign a user in; returns the new session token for the cookie. A new
        token on every sign-in prevents session fixation (an attacker planting
        a token they know before the victim signs in).
        """
        now = self.clock()
        self.sessions.delete_expired(now)
        user.last_seen_at = now
        token = secrets.token_urlsafe(32)
        expires_at = now + self.session_lifetime
        self.sessions.add(
            AuthSession(
                token_hash=hash_token(token),
                user_id=user.id,
                created_at=now,
                expires_at=expires_at,
            )
        )
        logger.info("User %s signed in.", user.id)
        return NewSession(token=token, expires_at=expires_at)

    def start_demo_session(self) -> Optional[NewSession]:
        """Sign in to the demo account, if there is one (see app/seed.py)."""
        demo = self.users.find_demo()
        return self.start_session(demo) if demo is not None else None

    def resolve_session(self, token: Optional[str]) -> ActiveSession:
        """The signed-in user for a session token; raises NotAuthenticatedError."""
        if not token:
            raise NotAuthenticatedError()
        auth_session = self.sessions.find_by_token_hash(hash_token(token))
        if auth_session is None:
            raise NotAuthenticatedError()

        now = self.clock()
        expires_at = _as_utc(auth_session.expires_at)
        if expires_at <= now:
            self.sessions.delete(auth_session)
            raise NotAuthenticatedError()

        user = self.users.get(auth_session.user_id)
        if user is None:
            raise NotAuthenticatedError()

        # Sliding expiry: extend while in use, at most once per refresh interval
        extended = False
        if now + self.session_lifetime - expires_at >= SESSION_REFRESH_INTERVAL:
            expires_at = now + self.session_lifetime
            auth_session.expires_at = expires_at
            user.last_seen_at = now
            extended = True
        return ActiveSession(user=user, expires_at=expires_at, extended=extended)

    def end_session(self, token: Optional[str]) -> None:
        """Sign out the browser holding this token (no error if it is not signed in)."""
        if not token:
            return
        auth_session = self.sessions.find_by_token_hash(hash_token(token))
        if auth_session is not None:
            self.sessions.delete(auth_session)
            logger.info("User %s signed out.", auth_session.user_id)


def _normalize_email(email: str) -> str:
    """The email in lower case; raises AccountError when it is not valid."""
    email = email.strip().lower()
    if len(email) > MAX_EMAIL_LENGTH or not EMAIL_PATTERN.match(email):
        raise AccountError("Email address is not valid.")
    return email


def _check_password_rules(password: str) -> None:
    if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        raise AccountError(
            f"Password must be {MIN_PASSWORD_LENGTH}-{MAX_PASSWORD_LENGTH} characters."
        )


def _verify(password_hash: str, password: str) -> bool:
    """Whether the password matches the hash (False for a wrong or damaged hash)."""
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False
