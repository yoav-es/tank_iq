# app/server.py
"""
TankIQ Server Module

This module initializes the FastAPI application, configures logging,
sets up middleware, and manages application lifespan events.
"""

import logging
import math
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

import app.api as api_module
from app.database import init_db
from app.rate_limit import limiter

# Logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Handle application startup and shutdown events.

    On startup:
        - Initialize the database schema.
    On shutdown:
        - Log application termination.
    """
    logger.info("Application starting up...")
    logger.info("Initializing database...")
    init_db()
    logger.info("Database initialization complete.")

    yield

    logger.info("Application shutting down.")


# FastAPI application initialization
app = FastAPI(
    title="TankIQ Fuel Tracker API",
    description="API for tracking vehicle fuel consumption and calculating statistics.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware configuration
# Note: Origins are set to '*' for development. Restrict in production.
_allowed = os.environ.get("ALLOWED_ORIGINS", "")
if _allowed:
    # Parse comma-separated origins from env var
    origins = [o.strip() for o in _allowed.split(",") if o.strip()]
else:
    # Default to permissive during development; override in production
    origins = ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API router
app.include_router(api_module.router)

# Rate limiting (limits are set per route in api.py; see app/rate_limit.py)
app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded):
    """
    Return 429 in the same {"detail": ...} shape as other API errors, with a
    Retry-After header (the limit's window, in seconds) so clients know when to retry.
    """
    retry_after = exc.limit.limit.get_expiry()
    return JSONResponse(
        status_code=429,
        content={"detail": f"Too many requests (limit: {exc.detail}). Please try again shortly."},
        headers={"Retry-After": str(retry_after)},
    )


def _json_safe(value):
    """Replace NaN and Infinity (not valid JSON) with their string form, recursively."""
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    return value


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """
    Return the standard 422 response, but safe to serialize.

    FastAPI echoes the rejected input back in each error. When that input is
    NaN or Infinity (accepted by Python's JSON parser), the default handler
    fails to serialize it and the client gets a 500 instead of a 422.
    """
    errors = [{**error, "input": _json_safe(error.get("input"))} for error in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(errors)})
