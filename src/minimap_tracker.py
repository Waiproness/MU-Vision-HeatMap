"""YOLO minimap detection with team-ring classification and per-frame deduplication."""
import logging
from pathlib import Path
from typing import Literal

import cv2
import numpy as np

from .config_loader import ROOT, Box, MinimapConfig
from .exporter import PositionEvent


def ring_team(crop: np.ndarray, box: Box) -> Literal["team_a", "team_b"] | None:
    """Count saturated pixels in an elliptical band, ignoring the portrait center."""
    x1, y1, x2, y2 = box
    width, height = x2-x1, y2-y1
    if min(width, height) < 3:
        return None
    pad = max(1, round(max(width, height)*.12))
    left, top = max(0, x1-pad), max(0, y1-pad)
    patch = crop[top:y2+pad, left:x2+pad]
    yy, xx = np.ogrid[:patch.shape[0], :patch.shape[1]]
    radius_sq = ((xx+left-x1)*2/width-1)**2 + ((yy+top-y1)*2/height-1)**2
    hue, saturation, value = cv2.split(cv2.cvtColor(patch, cv2.COLOR_BGR2HSV))
    band = (radius_sq >= .70**2) & (radius_sq <= 1.16**2)
    vivid = band & (saturation >= 80) & (value >= 70)
    cool = np.count_nonzero(vivid & (hue >= 35) & (hue <= 125))
    warm = np.count_nonzero(vivid & ((hue <= 25) | (hue >= 165)))
    if max(cool, warm) < max(5, band.sum()*.05) or cool == warm:
        return None
    return "team_a" if cool > warm else "team_b"


class MinimapTracker:
    """Reuse one YOLO instance and retain only current-frame boxes for debug."""

    def __init__(self, config: MinimapConfig, model_path: Path | None = None) -> None:
        """Disable detections on missing weights without inventing positions."""
        self.config = config
        self.boxes: dict[tuple[str, str], Box] = {}
        self.model = None
        path = model_path if model_path is not None else ROOT / config.model_path
        if not path.is_file():
            logging.warning("Missing minimap model %s. Continuing with empty positions.", path)
            return
        from ultralytics import YOLO

        self.model = YOLO(str(path))
        if self.model.task != "detect":
            raise ValueError(f"Expected a YOLO detection model: {path}")
        if any(name.startswith("dummy_") for name in self.model.names.values()):
            logging.warning("Dummy classes detected. Use these weights for pipeline testing only.")

    def track_frame(self, minimap_crop: np.ndarray, timestamp_sec: float) -> list[PositionEvent]:
        """Return the strongest detection of each agent on each team."""
        self.boxes.clear()
        if self.model is None:
            return []
        height, width = minimap_crop.shape[:2]
        result = self.model.predict(minimap_crop, conf=self.config.conf_threshold,
                                    iou=self.config.iou_threshold, verbose=False)[0]
        best: dict[tuple[str, str], PositionEvent] = {}
        for x1, y1, x2, y2, score, cls in result.boxes.data.cpu().tolist():
            if score < self.config.conf_threshold:
                continue
            box = (max(0, round(x1)), max(0, round(y1)),
                   min(width, round(x2)), min(height, round(y2)))
            team = ring_team(minimap_crop, box)
            if team is None:
                continue
            agent = result.names[int(cls)]
            key = (team, agent)
            if key in best and best[key].confidence >= score:
                continue
            best[key] = PositionEvent(
                timestamp=round(timestamp_sec, 3), agent=agent, team=team,
                x=min(1., max(0., (x1+x2)/(2*width))),
                y=min(1., max(0., (y1+y2)/(2*height))), confidence=score,
            )
            self.boxes[key] = box
        return list(best.values())

    def draw_debug(self, crop: np.ndarray, positions: list[PositionEvent]) -> np.ndarray:
        """Draw accepted detections on a copy of the latest minimap."""
        image = crop.copy()
        for event in positions:
            x, y, right, bottom = self.boxes[event.team, event.agent]
            color = (90, 255, 90) if event.team == "team_a" else (50, 75, 255)
            cv2.rectangle(image, (x, y), (right-1, bottom-1), color, 2)
            label = f"{event.agent} {event.team} {event.confidence:.2f}"
            font = cv2.FONT_HERSHEY_SIMPLEX
            (width, height), baseline = cv2.getTextSize(label, font, .4, 1)
            left = max(0, min(x, image.shape[1]-width-4))
            line = y-7 if y >= height+10 else bottom+height+5
            cv2.rectangle(image, (left, line-height-2), (left+width+4, line+baseline),
                          (20, 20, 20), -1)
            cv2.putText(image, label, (left+2, line), font, .4, color, 1, cv2.LINE_AA)
        return image
