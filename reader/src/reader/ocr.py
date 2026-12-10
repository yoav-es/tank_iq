"""Runs Tesseract on an image held in memory."""

import os
import subprocess

import cv2
import numpy as np

# One thread per Tesseract run: the reader runs several at once, and each
# taking every core made six of them together 4 times slower, not faster.
ENVIRONMENT = os.environ | {"OMP_THREAD_LIMIT": "1"}

# Only what a number on the receipt can contain: Tesseract then cannot turn a
# digit into a Hebrew letter that looks like it.
DIGITS = "0123456789.:/-"

# One run takes well under a second; a photo that keeps Tesseract busy longer
# is stopped (subprocess.TimeoutExpired) instead of holding the reader
TIMEOUT_SECONDS = 10


def ocr(image: np.ndarray, psm: int = 6, lang: str = "heb+eng", only: str | None = None) -> str:
    """Tesseract reads a PNG from stdin and writes text to stdout: the image never touches the disk.
    `only` limits the characters it may output."""
    ok, png = cv2.imencode(".png", image)
    if not ok:
        raise ValueError("could not encode the image")
    command = ["tesseract", "stdin", "stdout", "-l", lang, "--psm", str(psm)]
    if only:
        command += ["-c", f"tessedit_char_whitelist={only}"]
    result = subprocess.run(command, input=png.tobytes(), capture_output=True, check=True,
                            env=ENVIRONMENT, timeout=TIMEOUT_SECONDS)
    return result.stdout.decode("utf-8")
