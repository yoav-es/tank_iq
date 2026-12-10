# app/scan.py
"""
TankIQ Scanning

Reads the numbers of a fill-up from a photo of a receipt, a pump screen or a
trip meter, to fill in the form; the user checks them and saves as usual.
The reading itself is done by the receipt reader (reader/), a separate
service in its own container: Tesseract and OpenCV stay out of this image,
and a photo that crashes the reader cannot take the API down with it.

    browser --photo--> POST /scan/{kind} --photo--> reader --numbers--> browser

The photo policy (docs/design.md, section 11) applies to every line here:
- the photo is held in memory for this one request and is never written to
  disk, the database or a log, and neither are the numbers read from it;
- only signed-in users can scan, with a limit per user (ScanQuota) on top of
  the per-address rate limit, since each photo costs the server real work;
- photos are limited in size and type here, and in pixels by the reader.

The browser shrinks the photo before sending it, which also leaves its
metadata (location, phone model) behind; the reader ignores any that comes.
"""

import logging
import threading
import time
from collections import defaultdict, deque

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError

from app.config import Settings
from app.dependencies import CurrentUser
from app.models import ScanAvailability, ScanKind, ScanResult
from app.rate_limit import SCAN_LIMIT, limiter

logger = logging.getLogger(__name__)

# The browser sends photos shrunk to 2000 pixels on the longer side (the size
# the reader works at): 0.5 to 1.5 MB as a JPEG. nginx allows the same.
MAX_PHOTO_BYTES = 4 * 1024 * 1024
PHOTO_TYPES = {"image/jpeg", "image/png", "image/webp"}

# Reading a receipt takes about a second; a busy server, a few more
READER_TIMEOUT_SECONDS = 30.0

UNAVAILABLE = "Scanning is not available right now. Please type the numbers in."
# Anyone can open the demo, so it cannot send photos: reading them is the
# one costly thing a visitor could do over and over (the reader's CPU)
DEMO_NO_SCAN = "Scanning is turned off for the demo account. Please type the numbers in."


class ReaderError(Exception):
    """The reader could not be asked, or gave an answer that cannot be used."""


class PhotoRejectedError(Exception):
    """The reader refused the photo (too large, too many pixels, not a photo)."""

    def __init__(self, status: int):
        super().__init__(status)
        self.status = status


class ReaderClient:
    """
    Calls the reader service over HTTP. One per application (app.state.reader),
    so connections are reused; tests give it a fake transport instead of a
    running reader.
    """

    def __init__(self, base_url: str, transport: httpx.AsyncBaseTransport | None = None):
        self._client = httpx.AsyncClient(
            base_url=base_url, timeout=READER_TIMEOUT_SECONDS, transport=transport
        )

    async def read(self, kind: ScanKind, photo: bytes, content_type: str) -> ScanResult:
        """The numbers the reader found in the photo."""
        try:
            response = await self._client.post(
                f"/read/{kind}", files={"photo": ("photo", photo, content_type)}
            )
        except httpx.HTTPError as exc:
            # The exception's type only: its message could carry request details
            raise ReaderError(type(exc).__name__) from None
        if response.status_code in (413, 415, 422):
            raise PhotoRejectedError(response.status_code)
        if response.status_code != 200:
            raise ReaderError(f"status {response.status_code}")
        try:
            answer = response.json()
            # Checked like any input: only known fields, numbers that make sense
            return ScanResult(kind=kind, **answer["fields"])
        except (ValueError, KeyError, TypeError, ValidationError):
            raise ReaderError("unusable answer") from None

    async def close(self) -> None:
        await self._client.aclose()


def create_reader(settings: Settings) -> ReaderClient | None:
    """The reader client, or None when scanning is off (no reader_url)."""
    return ReaderClient(settings.reader_url) if settings.reader_url else None


class ScanQuota:
    """
    How many photos each user has had read in the last hour: at most `limit`.

    Kept in memory, which is enough for the one backend process this app runs
    (several processes would each keep their own count). Only times are
    kept, never what was read; a restart starts every count again.
    """

    WINDOW_SECONDS = 3600.0

    def __init__(self, limit: int):
        self.limit = limit
        self._times: dict[int, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def take(self, user_id: int, now: float | None = None) -> bool:
        """Count one scan for the user; False (nothing counted) when the limit is reached."""
        now = time.monotonic() if now is None else now
        with self._lock:
            times = self._times[user_id]
            while times and times[0] <= now - self.WINDOW_SECONDS:
                times.popleft()
            if len(times) >= self.limit:
                return False
            times.append(now)
            return True


router = APIRouter(prefix="/scan", tags=["Scanning"])


@router.get("", response_model=ScanAvailability)
def scan_availability(request: Request) -> ScanAvailability:
    """Whether photos can be read here; the app offers scanning only then."""
    return ScanAvailability(available=request.app.state.reader is not None)


async def _read_photo_body(request: Request) -> bytes:
    """The request body, refused (413) as soon as it grows past MAX_PHOTO_BYTES."""
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > MAX_PHOTO_BYTES:
            raise HTTPException(413, f"The photo is larger than {MAX_PHOTO_BYTES // 2**20} MB.")
    return bytes(body)


@router.post(
    "/{kind}",
    response_model=ScanResult,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {t: {"schema": {"type": "string", "format": "binary"}} for t in PHOTO_TYPES},
        }
    },
)
@limiter.limit(SCAN_LIMIT)
async def scan_photo(request: Request, kind: ScanKind, user: CurrentUser) -> ScanResult:
    """
    Read the numbers of a fill-up from one photo, sent as the request body
    (Content-Type image/jpeg, image/png or image/webp, up to 4 MB). `kind` says
    what it shows: receipt, pump (the pump's screen) or trip (the trip meter).

    Every number comes with `sure`; the app fills in only sure ones and asks
    for the rest to be typed. Nothing is stored: not the photo, not the numbers.
    """
    if user.is_demo:
        raise HTTPException(403, DEMO_NO_SCAN)
    reader: ReaderClient | None = request.app.state.reader
    if reader is None:
        raise HTTPException(503, UNAVAILABLE)
    content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if content_type not in PHOTO_TYPES:
        raise HTTPException(415, "Send a JPEG, PNG or WebP photo.")
    photo = await _read_photo_body(request)
    if not photo:
        raise HTTPException(422, "The photo is empty.")
    if not request.app.state.scan_quota.take(user.id):
        raise HTTPException(
            429, "You have scanned many photos in the last hour. Please type the numbers in."
        )

    try:
        return await reader.read(kind, photo, content_type)
    except PhotoRejectedError as exc:
        message = {
            413: "The photo is too large.",
            415: "Send a JPEG, PNG or WebP photo.",
        }.get(exc.status, "This file could not be opened as a photo.")
        raise HTTPException(exc.status, message) from None
    except ReaderError as exc:
        # What failed, never the photo or what was read from it
        logger.warning("Receipt reader failed: %s", exc)
        raise HTTPException(503, UNAVAILABLE) from None
