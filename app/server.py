# app/server.py
"""
TankIQ Server

Pattern: Application factory. create_app(settings) builds a complete, separate
application from a Settings object: database engine, routes, middleware and
error handlers. Production calls it once (the module-level `app` below, which
Uvicorn loads); tests call it with their own settings, e.g. a temporary
database, without patching any globals.
"""

import logging
import math
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from app.api import router
from app.config import Settings, get_settings
from app.db import create_db_engine, create_session_factory, run_migrations
from app.rate_limit import limiter
from app.services import EntryNotFoundError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    """Build the FastAPI application for the given settings (default: environment)."""
    settings = settings or get_settings()
    engine = create_db_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logger.info("Application starting up...")
        if settings.auto_migrate:
            run_migrations(engine, settings.database_url)
        yield
        engine.dispose()
        logger.info("Application shut down.")

    app = FastAPI(
        title="TankIQ Fuel Tracker API",
        description="API for tracking vehicle fuel consumption and calculating statistics.",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(router)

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


def _add_exception_handlers(app: FastAPI) -> None:
    """Turn known errors into consistent {"detail": ...} JSON responses."""

    @app.exception_handler(EntryNotFoundError)
    async def entry_not_found_handler(request: Request, exc: EntryNotFoundError):
        return JSONResponse(status_code=404, content={"detail": "Entry not found"})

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
