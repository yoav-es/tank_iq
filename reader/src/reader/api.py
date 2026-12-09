"""The reader as a small web service, for TankIQ's backend to call.

    uvicorn reader.api:app

It runs in its own container, reachable only by the backend in production
(Tesseract and OpenCV stay out of the backend's image). /docs lets a person
try it with a photo.

The photo policy (design notes section 11) applies here: the photo is read
into memory, never written to disk, and neither the photo nor the numbers read
from it are logged, also when something fails.
"""

from dataclasses import asdict

from fastapi import FastAPI, HTTPException, UploadFile

from reader.read import Kind, NotAPhoto, TooLarge, read

MAX_BYTES = 15 * 1024 * 1024  # a full-size phone photo is 3 to 12 MB
PHOTO_TYPES = {"image/jpeg", "image/png", "image/webp"}

app = FastAPI(
    title="TankIQ receipt reader",
    description="Reads the numbers of a fill-up from a photo of a receipt, a pump screen or a "
    "trip meter. Every number comes with `sure`; when it is false, the app asks the user to "
    "type or check it. Photos are read in memory and never kept.",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/read/{kind}")
def read_photo(kind: Kind, photo: UploadFile) -> dict:
    """Read one photo. `kind` says what it shows: receipt, pump (the pump's screen) or trip
    (the car's trip meter). Answers with each number found and whether the reader is sure.

    A plain `def`, not `async def`: reading takes a second or two of CPU, so FastAPI runs
    it in a worker thread instead of blocking every other request."""
    if photo.content_type not in PHOTO_TYPES:
        raise HTTPException(415, "Send a JPEG, PNG or WebP photo.")
    data = photo.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, f"The photo is larger than {MAX_BYTES // 1024 // 1024} MB.")
    try:
        reading = read(data, kind)
    except TooLarge:
        raise HTTPException(413, "The photo has too many pixels.") from None
    except NotAPhoto:
        raise HTTPException(422, "This file could not be opened as a photo.") from None
    return asdict(reading)
