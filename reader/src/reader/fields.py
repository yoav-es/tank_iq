"""Finds litres, price per litre and total in a receipt's recognised text.

Tesseract's text is noisy, but a fuel receipt checks itself: litres x price,
rounded to the agorot, is the total. So: collect every number shaped like a
field, allow the one misread seen on these receipts (the printer's dotted zero
read as 8 or 9), and keep the combination that multiplies out.
"""

import re
from collections import Counter
from dataclasses import dataclass
from itertools import product

# A number with a decimal separator. Tesseract reads the printed dot as a dot,
# dash, colon or comma, so any of them counts.
NUMBER = re.compile(r"(?<![\d.])(\d{1,4})[.\-:,](\d{2,3})(?![\d])")
# Misreads of the printer's zero (it has a dot in the middle).
LOOKS_LIKE_ZERO = {"8": "08", "9": "09"}

LITRES = (1.0, 200.0)   # a plausible fill-up
PRICE = (4.0, 12.0)     # a plausible price per litre in shekels
TOTAL = (5.0, 2500.0)


@dataclass
class Receipt:
    litres: float
    price: float
    total: float
    checked: bool  # True: all three were read and multiply out; False: price worked out from the other two


def numbers(texts: list[str]) -> tuple[Counter, Counter]:
    """(3-decimal numbers, 2-decimal numbers) with how often each was read.
    The total is printed several times on the receipt, so it tends to count high."""
    three, two = Counter(), Counter()
    for text in texts:
        for whole, fraction in NUMBER.findall(text):
            (three if len(fraction) == 3 else two)[f"{whole}.{fraction}"] += 1
    return three, two


def spellings(number: str) -> set[str]:
    """The number as read, plus every way its 8s and 9s could have been zeros."""
    options = [LOOKS_LIKE_ZERO.get(c, c) for c in number]
    return {"".join(p) for p in product(*options)}


def _within(value: float, limits: tuple[float, float]) -> bool:
    return limits[0] <= value <= limits[1]


def find_fields(texts: list[str]) -> Receipt | None:
    """The most likely (litres, price, total), or None if nothing adds up.

    First choice: all three were read and litres x price = total. Otherwise:
    litres and total were read and price = total / litres comes out as a
    plausible 3-decimal price. Ties go to the readings seen most often, then
    to the ones needing fewest zero corrections."""
    three, two = numbers(texts)

    def candidates(counter: Counter, limits) -> dict[float, tuple[int, int]]:
        """value -> (times read, corrections needed); the best spelling wins."""
        found: dict[float, tuple[int, int]] = {}
        for read, count in counter.items():
            for spelled in spellings(read):
                value = float(spelled)
                if _within(value, limits):
                    fixes = sum(a != b for a, b in zip(read, spelled))
                    score = (count, -fixes)
                    if value not in found or score > found[value]:
                        found[value] = score
        return found

    litres = candidates(three, LITRES)
    prices = candidates(three, PRICE)
    totals = candidates(two, TOTAL)

    def score(*parts):
        return (sum(p[0] for p in parts), sum(p[1] for p in parts))

    checked = [
        (score(litres[l], prices[p], totals[t]), Receipt(l, p, t, True))
        for l, p in product(litres, prices)
        for t in [round(l * p + 1e-9, 2)]
        if t in totals and l != p
    ]
    if checked:
        return max(checked, key=lambda c: c[0])[1]

    worked_out = []
    for l, t in product(litres, totals):
        p = round(t / l, 3)
        if _within(p, PRICE) and round(l * p + 1e-9, 2) == t:
            worked_out.append((score(litres[l], totals[t]), Receipt(l, p, t, False)))
    if worked_out:
        return max(worked_out, key=lambda c: c[0])[1]
    return None
