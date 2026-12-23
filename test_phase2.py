"""Offline checks for minimap data and inference without a model download."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

import cv2
import numpy as np
import yaml

from src.config_loader import MinimapConfig
from src.minimap_tracker import MinimapTracker
from tools.generate_synthetic_minimap import generate


class MinimapTests(unittest.TestCase):
    """Check dataset pairing, fallback, HSV classification and coordinates."""

    def test_dataset(self) -> None:
        """Regenerate a smaller dataset without stale labels or leakage."""
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            data = base / "dataset"
            generate(base, data, 10, 0.2, 42, True)
            generate(base, data, 5, 0.2, 42, True)
            names = yaml.safe_load((data / "data.yaml").read_text())["names"]
            for split, count in (("train", 4), ("val", 1)):
                labels = list((data / "labels" / split).glob("*.txt"))
                self.assertEqual(len(labels), count)
                for label in labels:
                    self.assertTrue((data / "images" / split / label.with_suffix(".png").name).exists())
                    rows = label.read_text().splitlines()
                    self.assertTrue(1 <= len(rows) <= 10)
                    for row in rows:
                        cls, x, y, w, h = map(float, row.split())
                        self.assertIn(int(cls), range(len(names)))
                        self.assertTrue(0 < w <= 1 and 0 < h <= 1)
                        self.assertTrue(w/2 <= x <= 1-w/2 and h/2 <= y <= 1-h/2)

    def test_tracking(self) -> None:
        """Choose the strongest box per team and agent on a nonsquare crop."""
        tracker = MinimapTracker(MinimapConfig(model_path="missing.pt"))
        crop = np.zeros((100, 200, 3), np.uint8)
        self.assertEqual(tracker.track_frame(crop, 0), [])
        cv2.circle(crop, (50, 40), 18, (0, 255, 0), 3)
        cv2.circle(crop, (150, 60), 18, (0, 0, 255), 3)
        result = Mock(names={0: "jett", 1: "sage"})
        result.boxes.data.cpu.return_value.tolist.return_value = [
            [31, 20, 71, 60, .6, 0], [30, 20, 70, 60, .92, 0],
            [130, 40, 170, 80, .8, 0], [30, 20, 70, 60, .2, 1]]
        tracker.model = Mock()
        tracker.model.predict.return_value = [result]
        events = tracker.track_frame(crop, 1.5)
        self.assertEqual([(e.team, e.x, e.y) for e in events],
                         [("team_a", .25, .4), ("team_b", .75, .6)])
        self.assertEqual(events[0].confidence, .92)
