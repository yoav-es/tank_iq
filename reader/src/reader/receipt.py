"""Finds the receipt in a photo and prepares it for Tesseract.

The receipt is the only large area that is both bright and colourless: the
dashboard is dark, the trip meter is red, and the chrome rings are bright but
thin. So: mask the bright grey pixels, keep the largest blob, cut it out.

Then the text is straightened: a receipt held in a hand is tilted, often by 5
to 15 degrees, and bent, and Tesseract misses numbers on lines that slope.
"""

from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

from reader.ocr import DIGITS, ocr

# HSV thresholds for "paper": low saturation, fairly bright. Thermal paper in a
# car is often in shade, so the brightness floor is low; the size of the blob,
# not its brightness, separates it from chrome.
MAX_SATURATION = 60
MIN_BRIGHTNESS = 130


def paper_mask(photo: np.ndarray) -> np.ndarray:
    """255 where the pixel looks like paper, 0 elsewhere, with the printed text filled in."""
    hsv = cv2.cvtColor(photo, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, (0, 0, MIN_BRIGHTNESS), (180, MAX_SATURATION, 255))
    # Opening removes thin chrome highlights; closing fills the dark text so the
    # receipt becomes one solid blob instead of white gaps between letters.
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((15, 15), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((41, 41), np.uint8))
    return mask


def find_receipt(photo: np.ndarray) -> np.ndarray:
    """The receipt's outline: the largest paper-coloured blob."""
    contours, _ = cv2.findContours(paper_mask(photo), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        raise ValueError("no receipt found")
    return max(contours, key=cv2.contourArea)


def crop_receipt(photo: np.ndarray, outline: np.ndarray) -> np.ndarray:
    """The receipt alone, everything outside it painted white.

    Not rotated: the receipt is photographed roughly upright and Tesseract
    handles a small tilt itself. Estimating the tilt from the blob's shape
    failed whenever a chrome ring merged into the blob (it turned a receipt
    on its side), so the simpler step is also the sturdier one.
    """
    blob = np.zeros(photo.shape[:2], np.uint8)
    cv2.drawContours(blob, [outline], -1, 255, cv2.FILLED)
    paper = photo.copy()
    paper[blob == 0] = 255
    x, y, w, h = cv2.boundingRect(outline)
    return paper[y:y + h, x:x + w]


def clean(receipt: np.ndarray) -> np.ndarray:
    """Black text on white: grayscale, then a threshold that adapts to shadows across the paper."""
    gray = cv2.cvtColor(receipt, cv2.COLOR_BGR2GRAY)
    return cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                 cv2.THRESH_BINARY, 41, 15)


def rotate(image: np.ndarray, degrees: float, background: int = 255) -> np.ndarray:
    """The image turned by `degrees` (counter-clockwise), grown so no corner is cut off."""
    h, w = image.shape[:2]
    turn = cv2.getRotationMatrix2D((w / 2, h / 2), degrees, 1)
    cos, sin = abs(turn[0, 0]), abs(turn[0, 1])
    new_w, new_h = int(h * sin + w * cos), int(h * cos + w * sin)
    turn[0, 2] += new_w / 2 - w / 2
    turn[1, 2] += new_h / 2 - h / 2
    return cv2.warpAffine(image, turn, (new_w, new_h), borderValue=background)


# How far a receipt's text is searched for a tilt, and in what steps
MAX_TILT = 15.0
TILT_STEP = 0.5


def text_angle(text: np.ndarray) -> float:
    """The turn that makes the lines of a cleaned receipt (black on white) level.

    Turned the right way, each line of text is a dark horizontal band with white
    between the lines, so the ink per pixel row varies the most. The outline of
    the paper is not used: a chrome ring touching it once turned a receipt on its side."""
    ink = cv2.resize(255 - text, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    angles = np.arange(-MAX_TILT, MAX_TILT + TILT_STEP / 2, TILT_STEP)
    spread = [rotate(ink, a, background=0).sum(axis=1, dtype=np.float64).var() for a in angles]
    return float(angles[int(np.argmax(spread))])


# Each straightened receipt is read at its measured angle and 3 degrees either
# side (a bent receipt has no single angle), in two ways that find different
# numbers: as a block of text, and as scattered text limited to digits.
# Measured on the tuned and dev photos: 16 of 19 receipts read, against 4 before.
OFFSETS = (-3.0, 0.0, 3.0)
PASSES = ((6, None), (11, DIGITS))


def receipt_texts(photo: np.ndarray) -> list[str]:
    """Everything Tesseract reads on the receipt in a photo, one text per pass.
    Raises ValueError when there is no receipt in the photo."""
    text = clean(crop_receipt(photo, find_receipt(photo)))
    level = text_angle(text)
    turned = [rotate(text, level + offset) for offset in OFFSETS]
    jobs = [(image, psm, only) for image in turned for psm, only in PASSES]
    # Each pass is its own Tesseract process, so they run side by side
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        return list(pool.map(lambda job: ocr(job[0], job[1], only=job[2]), jobs))
