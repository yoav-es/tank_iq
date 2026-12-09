# scripts/stress.py
"""
Stress test: draws receipts, trip meters and pump screens unlike the sample
photos, with known numbers, and scores what the reader makes of them.

    docker build --target stress -t tankiq-reader-stress .
    docker run --rm -v "$PWD:/app" tankiq-reader-stress python scripts/stress.py [count] [seed]

Each drawing varies on purpose (fonts, Hebrew or English labels, decimals,
extra numbers, tilt, colours, glare, blur, compression), so the score shows
which kinds of photo the reader cannot handle. A wrong answer is the one that
matters: the app would pre-fill it. Not sure only means typing it in.
Drawings that were read wrong are written to reports/stress/ to look at.
"""

import random
import sys
from collections import defaultdict
from glob import glob
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from dataset import ROOT
from reader.read import read

OUT = ROOT / "reports" / "stress"
FONT_DIR = "/usr/share/fonts"
# Fonts with both Hebrew and Latin letters and digits
FONTS = {
    "mono": ["dejavu/DejaVuSansMono.ttf", "freefont/FreeMono.ttf", "culmus/MiriamMonoCLM-Book.ttf",
             "liberation/LiberationMono-Regular.ttf"],
    "mono bold": ["dejavu/DejaVuSansMono-Bold.ttf", "freefont/FreeMonoBold.ttf",
                  "culmus/MiriamMonoCLM-Bold.ttf"],
    "sans": ["dejavu/DejaVuSans.ttf", "liberation/LiberationSans-Regular.ttf", "freefont/FreeSans.ttf"],
}


def font_file(kind: str, rng: random.Random) -> str:
    found = [f for name in FONTS[kind] for f in glob(f"{FONT_DIR}/**/{Path(name).name}", recursive=True)]
    return rng.choice(found)


# -------------------- Drawing helpers --------------------

def background(rng, w=1500, h=2000, light=False) -> np.ndarray:
    """A car interior: a dark (or, rarely, light) gradient with some texture."""
    top, bottom = (rng.randint(150, 200), rng.randint(130, 190)) if light else \
        (rng.randint(15, 70), rng.randint(15, 90))
    column = np.linspace(top, bottom, h)[:, None, None]
    tint = np.array([rng.uniform(0.85, 1.1) for _ in range(3)])
    image = np.repeat(np.repeat(column, w, axis=1), 3, axis=2) * tint
    image += np.random.default_rng(rng.randint(0, 10**6)).normal(0, 6, image.shape)
    return np.clip(image, 0, 255).astype(np.uint8)


def place(canvas: np.ndarray, item: np.ndarray, rng, tilt: float, height_share: float) -> np.ndarray:
    """Paste item (BGR) onto canvas, scaled to a share of its height and turned by `tilt` degrees."""
    scale = canvas.shape[0] * height_share / item.shape[0]
    scale = min(scale, canvas.shape[1] * 0.9 / item.shape[1])
    item = cv2.resize(item, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    h, w = item.shape[:2]
    turn = cv2.getRotationMatrix2D((w / 2, h / 2), tilt, 1)
    cos, sin = abs(turn[0, 0]), abs(turn[0, 1])
    nw, nh = int(h * sin + w * cos), int(h * cos + w * sin)
    turn[0, 2] += nw / 2 - w / 2
    turn[1, 2] += nh / 2 - h / 2
    turned = cv2.warpAffine(item, turn, (nw, nh))
    mask = cv2.warpAffine(np.full((h, w), 255, np.uint8), turn, (nw, nh))
    nw, nh = min(nw, canvas.shape[1]), min(nh, canvas.shape[0])
    x = rng.randint(0, canvas.shape[1] - nw)
    y = rng.randint(0, canvas.shape[0] - nh)
    region = canvas[y:y + nh, x:x + nw]
    keep = mask[:nh, :nw, None] > 127
    region[:] = np.where(keep, turned[:nh, :nw], region)
    return canvas


def camera(image: np.ndarray, rng, style: dict) -> bytes:
    """What a phone adds: a little perspective, uneven light, blur, noise, JPEG."""
    h, w = image.shape[:2]
    if style["perspective"]:
        d = style["perspective"] * w
        corners = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
        moved = corners + np.float32([[rng.uniform(-d, d), rng.uniform(-d, d)] for _ in range(4)])
        image = cv2.warpPerspective(image, cv2.getPerspectiveTransform(corners, moved), (w, h),
                                    borderMode=cv2.BORDER_REPLICATE)
    if style["shadow"]:
        x = np.linspace(rng.uniform(0.5, 0.8), 1.0, w)[None, :, None]
        image = (image * (x if rng.random() < 0.5 else x[:, ::-1])).astype(np.uint8)
    if style["blur"]:
        image = cv2.GaussianBlur(image, (0, 0), style["blur"])
    noise = np.random.default_rng(rng.randint(0, 10**6)).normal(0, 4, image.shape)
    image = np.clip(image + noise, 0, 255).astype(np.uint8)
    return cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, style["jpeg"]])[1].tobytes()


def camera_style(rng) -> dict:
    return {"perspective": rng.choice([0, 0, 0.03, 0.06]), "shadow": rng.random() < 0.4,
            "blur": rng.choice([0, 0, 1.0, 2.0]), "jpeg": rng.choice([60, 80, 95])}


# -------------------- Receipts --------------------

def visual(text: str) -> str:
    """Hebrew in the order a receipt printer puts it on paper (PIL draws left to right)."""
    return text[::-1]


def receipt(rng) -> tuple[bytes, dict, dict]:
    litres = round(rng.uniform(12, 70), 3)
    style = {"font": rng.choice(list(FONTS)), "size": rng.choice([22, 28, 34]), "lang": rng.choice(["he", "en"]),
             "price decimals": rng.choice([3, 3, 2]), "extras": rng.choice(["few", "many", "discount"]),
             "tilt": rng.choice([0, 5, 10, 15]) * rng.choice([-1, 1]), "background": rng.choice(["dark", "dark", "light"]),
             "size in photo": rng.choice(["large", "small"]), **camera_style(rng)}
    price = round(rng.uniform(5.5, 9.8), style["price decimals"])
    total = round(litres * price + 1e-9, 2)
    vat = round(total * 18 / 118, 2)
    he = style["lang"] == "he"

    def line(label_he, label_en, value):
        return f"{value}  {visual(label_he)}" if he else f"{label_en:<14}{value:>12}"

    p = f"{price:.{style['price decimals']}f}"
    lines = [visual("דלק ישיר בע\"מ") if he else "FUEL DIRECT LTD", visual("תחנת הדרום") if he else "SOUTH STATION",
             f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/2026   {rng.randint(6, 22):02d}:{rng.randint(0, 59):02d}",
             "-" * 26, line("מוצר: בנזין 95", "Product:", "95" if not he else "")]
    if style["extras"] == "discount":
        full = round(price + 0.30, style["price decimals"])
        lines += [line("מחיר מחירון:", "List price:", f"{full:.{style['price decimals']}f}"),
                  line("לפני הנחה:", "Before disc.:", f"{round(litres * full + 1e-9, 2):.2f}"),
                  line("הנחה לליטר:", "Disc./litre:", "0.300")]
    lines += [line("כמות:", "Volume L:", f"{litres:.3f}"), line("מחיר לליטר:", "Price/L:", p),
              line("סה\"כ:", "Total:", f"{total:.2f}")]
    if style["extras"] != "few":
        lines += [line("ללא מע\"מ:", "Net:", f"{total - vat:.2f}"), line("מע\"מ 18%:", "VAT 18%:", f"{vat:.2f}"),
                  line("משאבה:", "Pump:", f"{rng.randint(1, 12):02d}"),
                  line("כרטיס:", "Card:", f"****{rng.randint(1000, 9999)}"),
                  line("קבלה:", "Receipt no:", f"{rng.randint(100000, 999999)}")]
    lines += ["-" * 26, visual("תודה ונסיעה טובה") if he else "THANK YOU"]

    font = ImageFont.truetype(font_file(style["font"], rng), style["size"])
    width = int(max(font.getlength(t) for t in lines)) + 80
    step = int(style["size"] * 1.45)
    paper = Image.new("L", (width, step * len(lines) + 120), rng.randint(225, 252))
    draw = ImageDraw.Draw(paper)
    ink = rng.randint(10, 90)  # thermal print fades
    for i, text in enumerate(lines):
        x = width - 40 - font.getlength(text) if he else 40
        draw.text((x, 60 + i * step), text, font=font, fill=ink)
    paper = cv2.cvtColor(np.array(paper), cv2.COLOR_GRAY2BGR)
    canvas = background(rng, light=style["background"] == "light")
    share = 0.75 if style["size in photo"] == "large" else 0.45
    photo = place(canvas, paper, rng, style["tilt"], share)
    truth = {"amount": litres, "price_per_unit": price, "total": total}
    return camera(photo, rng, style), truth, style


# -------------------- 7-segment displays --------------------

PATTERNS = {"0": "1111110", "1": "0110000", "2": "1101101", "3": "1111001", "4": "0110011",
            "5": "1011011", "6": "1011111", "7": "1110000", "8": "1111111", "9": "1111011"}


def segment_digit(char: str, h: int, thick: float, gap: float) -> np.ndarray:
    """A lit (255) 7-segment digit on black, h pixels tall, segments a..g."""
    w = int(h * 0.6)
    t = max(2, int(h * thick))
    g = int(h * 0.05 * gap)  # the dark gap where two segments meet: 1 to 2.5% of the height
    half = h // 2
    boxes = [(t + g, 0, w - t - g, t), (w - t, t + g, w, half - g), (w - t, half + g, w, h - t - g),
             (t + g, h - t, w - t - g, h), (0, half + g, t, h - t - g), (0, t + g, t, half - g),
             (t + g, half - t // 2, w - t - g, half + t - t // 2)]
    image = np.zeros((h, w), np.uint8)
    for on, (x0, y0, x1, y1) in zip(PATTERNS[char], boxes):
        if on == "1":
            image[y0:y1, x0:x1] = 255
    if char == "1":
        image = image[:, w - t - 2:]
    return image


def segment_row(text: str, h: int, thick: float, gap: float, slant: float, point: int | None) -> np.ndarray:
    """Digits side by side, slanted like many car displays, with a decimal point before
    the last `point` digits."""
    space = np.zeros((h, max(4, h // 8)), np.uint8)
    parts = []
    for i, c in enumerate(text):
        parts += [segment_digit(c, h, thick, gap), space]
        if point and i == len(text) - point - 1:
            dot = np.zeros((h, max(4, h // 7)), np.uint8)
            dot[h - max(3, int(h * thick)):, : max(3, int(h * thick))] = 255
            parts.append(dot)
    row = np.hstack(parts)
    pad = int(h * slant) + 2
    row = cv2.copyMakeBorder(row, 0, 0, pad, pad, cv2.BORDER_CONSTANT, value=0)
    return cv2.warpAffine(row, np.float32([[1, -slant, slant * h], [0, 1, 0]]), (row.shape[1], h))


COLOURS = {"red": (30, 50, 255), "amber": (0, 150, 255), "green": (80, 255, 80), "blue": (255, 160, 60),
           "white": (235, 235, 235)}


def trip(rng) -> tuple[bytes, dict, dict]:
    km = rng.randint(1, 9999) / 10
    digits = str(int(round(km * 10)))
    if len(digits) == 1:
        digits = "0" + digits  # "0.7": the display shows a leading 0
    style = {"colour": rng.choice(list(COLOURS)), "height": rng.choice([60, 100, 150]),
             "thickness": rng.choice([0.10, 0.15, 0.20]), "slant": rng.choice([0, 0.1, 0.2]),
             "glow": rng.random() < 0.4, "other number": rng.choice(["none", "smaller", "bigger"]),
             "tilt": rng.choice([0, 4, 8]) * rng.choice([-1, 1]), **camera_style(rng)}
    h = style["height"]
    gap = rng.choice([0.2, 0.5])
    panel = np.zeros((int(h * 4.2), int(h * 6)), np.uint8)

    def put(mask, x, y):
        y2, x2 = min(panel.shape[0], y + mask.shape[0]), min(panel.shape[1], x + mask.shape[1])
        panel[y:y2, x:x2] = np.maximum(panel[y:y2, x:x2], mask[: y2 - y, : x2 - x])

    row = segment_row(digits, h, style["thickness"], gap, style["slant"], 1)
    put(row, int(h * 0.5), int(h * 1.6))
    if style["other number"] == "smaller":  # the car's total odometer, below
        put(segment_row(str(rng.randint(10000, 299999)), h // 2, style["thickness"], gap, style["slant"], None),
            int(h * 0.5), int(h * 3.0))
    elif style["other number"] == "bigger":  # a digital speedometer, above
        put(segment_row(str(rng.randint(30, 130)), int(h * 1.3), style["thickness"], gap, style["slant"], None),
            int(h * 2.5), 0)
    if style["glow"]:
        panel = np.maximum(panel, (cv2.GaussianBlur(panel, (0, 0), h / 12) * 0.6).astype(np.uint8))
    lit = cv2.cvtColor(panel, cv2.COLOR_GRAY2BGR).astype(float) / 255 * np.array(COLOURS[style["colour"]])
    display = np.clip(lit + rng.randint(5, 25), 0, 255).astype(np.uint8)
    canvas = background(rng)
    photo = place(canvas, display, rng, style["tilt"], rng.choice([0.3, 0.5]))
    return camera(photo, rng, style), {"distance": km}, style


def pump(rng) -> tuple[bytes, dict, dict]:
    litres = round(rng.uniform(12, 70), 3)
    price = round(rng.uniform(5.5, 9.8), 3)
    total = round(litres * price + 1e-9, 2)
    style = {"lcd": rng.choice(["grey", "green", "blue-grey"]), "height": rng.choice([60, 100]),
             "thickness": rng.choice([0.12, 0.18]), "glare": rng.random() < 0.4,
             "price row": rng.choice(["small", "same size"]), "frame": rng.random() < 0.6,
             "tilt": rng.choice([0, 4, 8]) * rng.choice([-1, 1]), **camera_style(rng)}
    h = style["height"]
    rows = [(f"{total:.2f}".replace(".", ""), h, 2), (f"{litres:.3f}".replace(".", ""), h, 3),
            (f"{price:.3f}".replace(".", ""), h if style["price row"] == "same size" else int(h * 0.6), 3)]
    width = int(h * 5.5)
    ink = np.zeros((int(h * 4.6), width), np.uint8)
    y = int(h * 0.3)
    for text, size, point in rows:
        row = segment_row(text, size, style["thickness"], 0.4, 0.08, point)
        x = width - row.shape[1] - int(h * 0.3)  # right-aligned, like a pump
        ink[y:y + size, max(0, x):x + row.shape[1]] = row[:, : min(row.shape[1], width - max(0, x))]
        y += int(size * 1.4)
    base = {"grey": (190, 195, 195), "green": (170, 205, 180), "blue-grey": (205, 190, 175)}[style["lcd"]]
    lcd = np.full((*ink.shape, 3), base, np.float64)
    lcd[ink > 127] = (35, 40, 40)
    if style["glare"]:
        glare = np.linspace(0, rng.uniform(40, 80), ink.shape[1])[None, :, None]
        lcd = lcd + (glare if rng.random() < 0.5 else glare[:, ::-1])
    lcd = np.clip(lcd, 0, 255).astype(np.uint8)
    if style["frame"]:
        lcd = cv2.copyMakeBorder(lcd, h // 3, h // 3, h // 3, h // 3, cv2.BORDER_CONSTANT, value=(40, 40, 45))
    canvas = background(rng, light=True)
    photo = place(canvas, lcd, rng, style["tilt"], 0.45)
    return camera(photo, rng, style), {"amount": litres, "total": total}, style


# -------------------- Scoring --------------------

def outcome(fields: dict, truth: dict) -> str:
    """wrong: a number given as sure, but not the true one. right: every number sure and true."""
    sure = {k: f.value for k, f in fields.items() if f.sure and f.value is not None}
    if any(abs(v - truth[k]) > 1e-6 for k, v in sure.items() if k in truth):
        return "wrong"
    return "right" if all(k in sure for k in truth) else "unsure"


def main() -> int:
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    rng = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.jpg"):
        old.unlink()
    for name, make, kind in (("receipt", receipt, "receipt"), ("trip meter", trip, "trip"), ("pump screen", pump, "pump")):
        totals = defaultdict(int)
        by_style = defaultdict(lambda: defaultdict(int))
        for i in range(count):
            data, truth, style = make(rng)
            reading = read(data, kind)
            result = outcome(reading.fields, truth)
            totals[result] += 1
            for key, value in style.items():
                by_style[(key, str(value))][result] += 1
            if result == "wrong":
                (OUT / f"{kind}-{i:03d}.jpg").write_bytes(data)
                got = {k: f.value for k, f in reading.fields.items()}
                print(f"  WRONG {kind}-{i:03d}: read {got}, true {truth}, {style}")
        print(f"\n{name}: {totals['right']} right, {totals['unsure']} not sure, {totals['wrong']} wrong, of {count}")
        print("  by style (right / not sure / wrong):")
        for (key, value), counts in sorted(by_style.items()):
            print(f"    {key:>16} = {value:<10} {counts['right']:3} / {counts['unsure']:3} / {counts['wrong']:3}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
