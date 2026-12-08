"""Runs Tesseract on an image held in memory."""

import subprocess

import cv2
import numpy as np

# Only what a number on the receipt can contain: Tesseract then cannot turn a
# digit into a Hebrew letter that looks like it.
DIGITS = "0123456789.:/-"


def ocr(image: np.ndarray, psm: int = 6, lang: str = "heb+eng", only: str | None = None) -> str:
    """Tesseract reads a PNG from stdin and writes text to stdout: the image never touches the disk.
    `only` limits the characters it may output."""
    ok, png = cv2.imencode(".png", image)
    if not ok:
        raise ValueError("could not encode the image")
    command = ["tesseract", "stdin", "stdout", "-l", lang, "--psm", str(psm)]
    if only:
        command += ["-c", f"tessedit_char_whitelist={only}"]
    result = subprocess.run(command, input=png.tobytes(), capture_output=True, check=True)
    return result.stdout.decode("utf-8")
