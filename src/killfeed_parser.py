"""Detect paired team panels, recognize names and match optional HUD icons."""
import logging
import string
from collections.abc import Iterator
from pathlib import Path

import cv2
import numpy as np
from easyocr import Reader

from .config_loader import ROOT, Box
from .exporter import Kill, Player
from .round_tracker import parse_timer

NAMES = string.ascii_letters + string.digits + "_- "


def read_text(reader: Reader, crop: np.ndarray, allowed: str) -> str:
    """Recognize one bright HUD text line with a shared recognition-only model."""
    if not crop.size:
        return ""
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    mask = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                 cv2.THRESH_BINARY, 31, -5)
    mask[gray < 155] = 0
    x, y, w, h = cv2.boundingRect(mask)
    if w < 5 or h < 12:
        return ""
    line = cv2.copyMakeBorder(mask[y:y+h, x:x+w], 6, 6, 6, 6,
                              cv2.BORDER_CONSTANT, value=0)
    results = reader.recognize(line, allowlist=allowed, detail=1)
    if not results or results[0][2] < 0.25:
        return ""
    return results[0][1].strip()


def read_timer(reader: Reader, crop: np.ndarray) -> int | None:
    """Retry a malformed clock by splitting at the two dots of the colon."""
    raw = read_text(reader, crop, "0123456789:")
    seconds = parse_timer(raw)
    if seconds is not None or ":" not in raw:
        return seconds
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    stats = cv2.connectedComponentsWithStats((gray > 155).astype(np.uint8))[2]
    dots = [(int(x), int(y), int(w)) for x, y, w, h, area in stats[1:]
            if 2 <= w <= 9 and 2 <= h <= 9 and area >= 5]
    for x, y, width in dots:
        if any(abs(x-u) <= 2 and v-y >= 6 for u, v, _ in dots):
            minutes = read_text(reader, crop[:, :x], string.digits)
            rest = read_text(reader, crop[:, x+width:], string.digits)
            return parse_timer(f"{minutes}:{rest}")
    return None


def read_hud(reader: Reader, crops: dict[str, np.ndarray]) -> tuple[tuple[int, int] | None, int | None]:
    """Read scores independently so a missing digit never becomes zero."""
    scores = [read_text(reader, crops[key], string.digits)
              for key in ("score_left", "score_right")]
    timer = read_timer(reader, crops["round_timer"])
    if all(s.isdigit() and len(s) <= 2 for s in scores):
        return (int(scores[0]), int(scores[1])), timer
    return None, timer


def panels(mask: np.ndarray) -> list[Box]:
    """Join horizontal gaps from lettering without merging adjacent rows."""
    joined = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 25), np.uint8))
    contours, _ = cv2.findContours(joined, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if 18 <= h <= 65 and 1.4 * h <= w <= 400 and cv2.contourArea(contour) > w*h*0.4:
            boxes.append((x, y, x+w, y+h))
    return sorted(boxes, key=lambda box: box[1])


def rows(image: np.ndarray) -> Iterator[tuple[Box, Box, bool]]:
    """Pair nearby green and red panels sharing a baseline, once each."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    green = cv2.inRange(hsv, (35, 60, 45), (99, 255, 255))
    red = cv2.inRange(hsv, (0, 70, 45), (12, 255, 255))
    red |= cv2.inRange(hsv, (165, 70, 45), (179, 255, 255))
    opponents = panels(red)
    for a in panels(green):
        for b in opponents:
            left, right = sorted((a, b))
            gap = right[0] - left[2]
            if abs(a[1]-b[1]) <= 9 and abs(a[3]-b[3]) <= 10 and -12 <= gap <= 190:
                opponents.remove(b)
                yield left, right, left == a
                break


def load_templates(folder: Path) -> dict[str, np.ndarray]:
    """Read nonconstant grayscale icons once, using filenames as labels."""
    templates = {}
    for path in sorted(folder.glob("*")):
        if path.suffix.lower() not in {".png", ".jpg", ".jpeg"} or not path.is_file():
            continue
        raw = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
        if raw is None:
            logging.warning("Skipping unreadable template %s", path)
            continue
        icon = raw if raw.ndim == 2 else cv2.cvtColor(raw, cv2.COLOR_BGR2GRAY)
        if raw.ndim == 3 and raw.shape[2] == 4:
            icon = cv2.multiply(icon, raw[:, :, 3], scale=1/255)
        if icon.shape[0] > 65:
            # API icons include the original HUD padding. Scale the entire canvas.
            height = 36 if folder.name == "agents" else 20
            width = max(1, round(icon.shape[1] * height / icon.shape[0]))
            icon = cv2.resize(icon, (width, height), interpolation=cv2.INTER_AREA)
        if icon.std() < 1:
            logging.warning("Skipping unusable template %s", path)
            continue
        templates[path.stem] = icon
    if not templates:
        logging.warning("No templates in %s. Unmatched labels will be null.", folder)
    return templates


def match(image: np.ndarray, templates: dict[str, np.ndarray]) -> str | None:
    """Return the strongest same-scale normalized template above threshold."""
    if not templates or not image.size:
        return None
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    best, label = 0.78, None
    for name, icon in templates.items():
        if icon.shape[0] > gray.shape[0] or icon.shape[1] > gray.shape[1]:
            continue
        score = cv2.matchTemplate(gray, icon, cv2.TM_CCOEFF_NORMED).max()
        if score >= best:
            best, label = score, name
    return label


class KillfeedParser:
    """Parse a standard two-color 1080p killfeed."""

    def __init__(self, reader: Reader, assets: Path = ROOT / "assets") -> None:
        """Share one OCR reader and cache templates across frames."""
        self.reader = reader
        self.agents = load_templates(assets / "agents")
        self.weapons = load_templates(assets / "weapons")
        marker = self.weapons.pop("headshot", None)
        self.headshot = {} if marker is None else {"headshot": marker}

    def parse(self, image: np.ndarray, timestamp: float) -> Iterator[Kill]:
        """Read the left killer and right victim, ignoring ambiguous empty rows."""
        for left, right, green_first in rows(image):
            x, y, r, b = left
            u, v, end, bottom = right
            # Portraits occupy roughly one row height at the outer ends.
            killer = read_text(self.reader, image[y+2:b-2, x+b-y:r-3], NAMES)
            victim = read_text(self.reader, image[v+2:bottom-2, u+3:end-(bottom-v)], NAMES)
            if not killer or not victim:
                continue
            center = image[min(y,v):max(b,bottom), max(x,r-35):min(end,u+35)]
            yield Kill(
                timestamp=round(timestamp, 3),
                killer=Player(name=killer, team="team_a" if green_first else "team_b",
                              agent=match(image[y:b, x:r], self.agents)),
                victim=Player(name=victim, team="team_b" if green_first else "team_a",
                              agent=match(image[v:bottom, u:end], self.agents)),
                weapon=match(center, self.weapons),
                is_headshot=bool(match(center, self.headshot)) if self.headshot else None,
            )
