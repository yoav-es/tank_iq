# scripts/dataset.py
"""
The labelled photos and which set each belongs to, for the measuring scripts.

- tuned: photos 001-008, the rules were first written on them;
- dev:   newer photos the rules may be tuned on;
- test:  every third newer photo, kept aside: never looked at while tuning,
         only scored, so its score shows how the reader does on unseen photos.
"""

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LABELS = ROOT / "data" / "labels.csv"
PHOTOS = ROOT / "data" / "photos"
SETS = ("tuned", "dev", "test")


def which_set(photo: str) -> str:
    number = int(photo.split("-")[1].split(".")[0])
    if number <= 8:
        return "tuned"
    return "test" if number % 3 == 0 else "dev"


def labels() -> list[dict]:
    return [r | {"set": which_set(r["photo"])} for r in csv.DictReader(LABELS.open(encoding="utf-8"))]


def summary(results: list[tuple[str, str]], what: str) -> str:
    """results: (set, outcome) with outcome right / unsure / wrong.
    One line per set: wrong answers matter most, since the app would pre-fill them."""
    lines = []
    for name in SETS:
        outcomes = [o for s, o in results if s == name]
        if outcomes:
            counts = {o: outcomes.count(o) for o in ("right", "unsure", "wrong")}
            lines.append(f"{name:5}  {counts['right']:3} right  {counts['unsure']:3} not sure (typed by hand)"
                         f"  {counts['wrong']:3} wrong   of {len(outcomes)} {what}")
    return "\n".join(lines)
