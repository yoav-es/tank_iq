"""The display model: a small network that reads one row of a display at once.

Trained on drawn displays only (train/train.py): 7-segment digits with and
without gaps between the segments, ordinary display fonts and dot-matrix
digits, with a phone's blur, glare and tilt. It runs here with OpenCV, so the
service needs no machine-learning library: models/digits.onnx is the network,
models/digits.json its format and scores.

For each of its 40 columns the network gives a probability for every character
and for "nothing here"; collapsing repeats and dropping the nothings gives the
text (greedy CTC decoding), so where one digit ends never has to be found.
"""

import json
import threading
from pathlib import Path

import cv2
import numpy as np

MODELS = Path(__file__).resolve().parent / "models"
HEIGHT, WIDTH = 32, 160
CHARS = "0123456789."  # class 0 is "nothing here", class i + 1 is CHARS[i]

_net = None
_lock = threading.Lock()  # one OpenCV network is not safe to run from two threads at once


def to_input(gray: np.ndarray) -> np.ndarray:
    """A row (light digits on dark) as the network takes it: 32 high, padded or
    squeezed to 160 wide, 0 to 1. Training uses this same function."""
    h, w = gray.shape
    width = min(WIDTH, max(1, round(w * HEIGHT / h)))
    resized = cv2.resize(gray, (width, HEIGHT), interpolation=cv2.INTER_AREA)
    pad = int(np.median(np.concatenate([resized[:, 0], resized[:, -1]])))
    out = np.full((HEIGHT, WIDTH), pad, np.uint8)
    out[:, :width] = resized
    return out.astype(np.float32) / 255


def decode(columns: np.ndarray) -> list[tuple[str, float]]:
    """(batch, classes, 1, 40) network output -> (text, confidence) per row.
    Confidence is the least certain character's probability: one doubtful
    digit makes the whole number doubtful."""
    out = []
    for scores in columns.reshape(columns.shape[0], columns.shape[1], -1):
        shifted = np.exp(scores - scores.max(0))
        probs = shifted / shifted.sum(0)
        best = probs.argmax(0)
        text, sure, last = "", 1.0, 0
        for t, c in enumerate(best):
            if c != last and c != 0:
                text += CHARS[c - 1]
                sure = min(sure, float(probs[c, t]))
            last = c
        out.append((text, sure if text else 0.0))
    return out


def available() -> bool:
    return (MODELS / "digits.onnx").exists()


def read_rows(crops: list[np.ndarray]) -> list[tuple[str, float]]:
    """Read rows cut out of a photo (grayscale, light digits on dark)."""
    global _net
    if not crops:
        return []
    batch = np.stack([to_input(c) for c in crops])[:, None]
    with _lock:
        if _net is None:
            _net = cv2.dnn.readNetFromONNX(str(MODELS / "digits.onnx"))
        _net.setInput(batch)
        columns = _net.forward()
    return decode(columns)


def scores() -> dict:
    """How the model did when it was trained (models/digits.json)."""
    return json.loads((MODELS / "digits.json").read_text(encoding="utf-8"))
