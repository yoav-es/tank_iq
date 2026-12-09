# app/rate_limit.py
"""
TankIQ Rate Limiting

Per-route request limits, applied by SlowAPI inside the backend. nginx adds a
coarser per-IP limit in front of it (see nginx.conf).

Clients are identified by IP address. Behind nginx, the real client IP comes
from the X-Forwarded-For header, which Uvicorn reads (--proxy-headers in
backend.dockerfile); without that, every request would appear to come from
nginx and all users would share one limit.

Set TANKIQ_RATE_LIMIT=off to disable limits, e.g. for local load testing
(read in app/config.py and applied by create_app in app/server.py).
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

READ_LIMIT = "60/minute"  # page loads refresh entries and stats often
WRITE_LIMIT = "30/minute"  # a person adds a few entries per visit
BULK_LIMIT = "5/minute"  # each call can carry up to MAX_BULK_ENTRIES rows
EXPORT_LIMIT = "10/minute"  # builds the whole CSV file each time
PURGE_LIMIT = "3/hour"  # rare and destructive
LOGIN_LIMIT = "5/minute"  # slows down password guessing (also password confirmations)
DEMO_LIMIT = "10/minute"  # each demo sign-in creates a session
SCAN_LIMIT = "10/minute"  # each photo takes the reader a second or two (and see app/scan.py)

limiter = Limiter(key_func=get_remote_address)
