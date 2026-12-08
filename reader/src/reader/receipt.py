"""Finds the receipt in a photo and prepares it for Tesseract.

The receipt is the only large area that is both bright and colourless: the
dashboard is dark, the trip meter is red, and the chrome rings are bright but
thin. So: mask the bright grey pixels, keep the largest blob, cut it out.
"""

import cv2
import numpy as np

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
