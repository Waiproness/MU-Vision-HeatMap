"""Crop and annotate HUD regions."""
from pathlib import Path

import cv2
import numpy as np

from .config_loader import Box


def extract(frame: np.ndarray, boxes: dict[str, Box]) -> dict[str, np.ndarray]:
    """Return views into a validated BGR frame."""
    return {name: frame[y:b, x:r] for name, (x, y, r, b) in boxes.items()}


def draw_debug(frame: np.ndarray, boxes: dict[str, Box]) -> np.ndarray:
    """Draw named rectangles on a copy of the full frame."""
    image = frame.copy()
    for name, (x, y, r, b) in boxes.items():
        cv2.rectangle(image, (x, y), (r - 1, b - 1), (0, 255, 255), 2)
        cv2.putText(image, name, (x, b + 19 if b < 1050 else b - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1, cv2.LINE_AA)
    return image


def save_debug(path: Path, frame: np.ndarray, boxes: dict[str, Box]) -> None:
    """Write a labeled PNG, reporting filesystem errors."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(cv2.imencode(".png", draw_debug(frame, boxes))[1].tobytes())
