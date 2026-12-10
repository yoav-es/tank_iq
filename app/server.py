# app/server.py
"""
TankIQ Server

Pattern: Application factory. create_app(settings) builds a complete, separate
application from a Settings object: database engine, routes, middleware and
error handlers. Production calls it once (the module-level `app` below, which
Uvicorn loads); tests call it with their own settings, e.g. a temporary
database, without patching any globals.
"""

import asyncio
import logging
import math
from contextlib import asynccontextmanager, suppress
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from app import __version__
from app.account_api import router as account_router
from app.api import router
from app.auth import (
    AccountError,
    DemoAccountError,
    InvalidCredentialsError,
    NotAuthenticatedError,
    PasswordConfirmationError,
)
from app.auth_api import router as auth_router
from app.config import Settings, get_settings
from app.daily import run_daily
from app.db import create_db_engine, create_session_factory, run_migrations
from app.dependencies import clear_session_cookie
from app.rate_limit import limiter
from app.scan import ScanQuota, create_reader
from app.scan import router as scan_router
from app.services import (
    EntryNotFoundError,
    EntryRuleError,
    VehicleNotFoundError,
    VehicleRuleError,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)
# SlowAPI logs the client's IP address whenever a limit is exceeded; IP
# addresses are personal data, and the 429 response says enough
logging.getLogger("slowapi").setLevel(logging.ERROR)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the FastAPI application for the given settings (default: environment)."""
    settings = settings or get_settings()
    engine = create_db_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logger.info("Application starting up...")
        if settings.auto_migrate:
            run_migrations(engine, settings.database_url)
        # Daily jobs (app/daily.py): a background task, started once the
        # migrations are done and cancelled when the server stops
        daily = None
        if settings.daily_jobs:
            daily = asyncio.create_task(run_daily(app.state.session_factory, settings))
        yield
        if daily is not None:
            daily.cancel()
            with suppress(asyncio.CancelledError):
                await daily
        if app.state.reader is not None:
            await app.state.reader.close()
        engine.dispose()
        logger.info("Application shut down.")

    app = FastAPI(
        title="TankIQ Fuel Tracker API",
        description="API for tracking vehicle fuel consumption and calculating statistics.",
        version=__version__,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)
    # Scanning: the reader service (None when scanning is off) and each user's count
    app.state.reader = create_reader(settings)
    app.state.scan_quota = ScanQuota(settings.scans_per_hour)

    _add_cross_site_write_check(app, settings)

    # CORS only when origins are configured. Never use "*" here: with
    # credentials allowed, Starlette then echoes any caller's origin, letting
    # every website read responses sent with the user's cookie.
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    # Added last, so it wraps the middleware above and its replies get the header too
    _add_no_store(app)

    app.include_router(router)
    app.include_router(auth_router)
    app.include_router(account_router)
    app.include_router(scan_router)

    # Rate limiting (limits are set per route in api.py; see app/rate_limit.py).
    # The limiter is shared by the route decorators, so it is configured here.
    limiter.enabled = settings.rate_limit
    app.state.limiter = limiter

    _add_exception_handlers(app)
    return app


def _json_safe(value):
    """Replace NaN and Infinity (not valid JSON) with their string form, recursively."""
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    return value


UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _origin_of(url: str) -> str:
    """scheme://host[:port] of a URL ("" if it has none)."""
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}" if parts.scheme and parts.netloc else ""


def _add_cross_site_write_check(app: FastAPI, settings: Settings) -> None:
    """
    CSRF protection: reject changes (POST, PUT, PATCH, DELETE) sent by another site.

    A browser attaches the session cookie to requests that another site
    triggers, e.g. a hidden form posting to /api/entries/. The SameSite=Lax
    cookie already stops most of these; as a second defence, the request's
    Origin header (or, without it, the Referer) must be this app's own origin
    or a trusted one. Browsers always set Origin on such requests and pages
    cannot fake it. Requests with neither header do not come from a web page
    (e.g. curl), so they are not cross-site requests and pass.
    """
    trusted = set(settings.trusted_origin_list)

    @app.middleware("http")
    async def reject_cross_site_writes(request: Request, call_next):
        if request.method in UNSAFE_METHODS:
            source = request.headers.get("origin")
            if source is None and request.headers.get("referer"):
                source = _origin_of(request.headers["referer"])
            if source is not None:
                own = f"{request.url.scheme}://{request.headers.get('host', '')}"
                if source.rstrip("/") not in trusted | {own}:
                    logger.warning("Blocked cross-site %s from %s.", request.method, source)
                    return JSONResponse(
                        status_code=403, content={"detail": "Cross-site request blocked."}
                    )
        return await call_next(request)


def _add_no_store(app: FastAPI) -> None:
    """
    Tell browsers and proxies not to keep any API reply (Cache-Control: no-store).

    The replies are one user's own data. Without the header a browser may keep
    a copy on disk, and a proxy in between may store it; no-store forbids both
    (OWASP's rule for replies with sensitive data). The backend serves only the
    API (nginx serves the pages), so this covers every reply. It is set here,
    not in nginx: an add_header there would drop nginx's security headers.
    A route that sets its own Cache-Control keeps it.
    """

    @app.middleware("http")
    async def no_store(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("Cache-Control", "no-store")
        return response


def _add_exception_handlers(app: FastAPI) -> None:
    """Turn known errors into consistent {"detail": ...} JSON responses."""

    @app.exception_handler(InvalidCredentialsError)
    async def invalid_credentials_handler(request: Request, exc: InvalidCredentialsError):
        # One message for unknown user and wrong password, so it does not
        # reveal which accounts exist
        return JSONResponse(status_code=401, content={"detail": "Invalid username or password."})

    @app.exception_handler(PasswordConfirmationError)
    async def password_confirmation_handler(request: Request, exc: PasswordConfirmationError):
        # 403, not 401: the user stays signed in, only this action is refused
        return JSONResponse(status_code=403, content={"detail": "The password is incorrect."})

    @app.exception_handler(DemoAccountError)
    async def demo_account_handler(request: Request, exc: DemoAccountError):
        return JSONResponse(
            status_code=403, content={"detail": "This is not available for the demo account."}
        )

    @app.exception_handler(AccountError)
    async def account_error_handler(request: Request, exc: AccountError):
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(NotAuthenticatedError)
    async def not_authenticated_handler(request: Request, exc: NotAuthenticatedError):
        response = JSONResponse(status_code=401, content={"detail": "Not signed in."})
        # Drop a cookie that no longer matches a session
        clear_session_cookie(response, request.app.state.settings)
        return response

    @app.exception_handler(EntryNotFoundError)
    async def entry_not_found_handler(request: Request, exc: EntryNotFoundError):
        return JSONResponse(status_code=404, content={"detail": "Entry not found"})

    @app.exception_handler(EntryRuleError)
    async def entry_rule_handler(request: Request, exc: EntryRuleError):
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(VehicleNotFoundError)
    async def vehicle_not_found_handler(request: Request, exc: VehicleNotFoundError):
        # Also for another user's car: the answer does not reveal that it exists
        return JSONResponse(status_code=404, content={"detail": "Vehicle not found"})

    @app.exception_handler(VehicleRuleError)
    async def vehicle_rule_handler(request: Request, exc: VehicleRuleError):
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded):
        """
        429 with a Retry-After header (the limit's window, in seconds) so
        clients know when to retry.
        """
        retry_after = exc.limit.limit.get_expiry()
        return JSONResponse(
            status_code=429,
            content={
                "detail": f"Too many requests (limit: {exc.detail}). Please try again shortly."
            },
            headers={"Retry-After": str(retry_after)},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        """
        The standard 422 response, but safe to serialize.

        FastAPI echoes the rejected input back in each error. When that input is
        NaN or Infinity (accepted by Python's JSON parser), the default handler
        fails to serialize it and the client gets a 500 instead of a 422.
        """
        errors = [{**error, "input": _json_safe(error.get("input"))} for error in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": jsonable_encoder(errors)})


# The application Uvicorn serves: `uvicorn app.server:app`
app = create_app()
