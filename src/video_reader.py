"""Stream samples without decoding every skipped frame into Python."""
from collections.abc import Callable, Iterator
from math import isfinite
from pathlib import Path

import cv2
import numpy as np


def read_video(video: Path, sample_fps: float, max_seconds: float | None = None,
               start: float = 0, *, checkpoint: Callable[[], None] | None = None
               ) -> Iterator[tuple[int, float, np.ndarray]]:
    """Yield frame index, nominal CFR time and BGR image up to an exclusive limit."""
    cap = cv2.VideoCapture(str(video))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not cap.isOpened() or not isfinite(fps) or fps <= 0:
            raise ValueError(f"Cannot open video or read FPS: {video}")
        if not isfinite(start) or start < 0 or not isfinite(sample_fps) or sample_fps <= 0:
            raise ValueError("Invalid start time or sample rate")
        if max_seconds is not None and (not isfinite(max_seconds) or max_seconds <= start):
            raise ValueError("Invalid duration")
        first = index = round(start * fps)
        if first and not cap.set(cv2.CAP_PROP_POS_FRAMES, first):
            raise ValueError("Cannot seek to requested time")
        step = max(1.0, fps / sample_fps)
        target, count = first, 0
        while max_seconds is None or index / fps < max_seconds:
            if checkpoint:
                checkpoint()
            if not cap.grab():
                break
            if index == target:
                ok, frame = cap.retrieve()
                if not ok:
                    raise ValueError(f"Decode failed at frame {index}")
                if frame.shape[:2] != (1080, 1920):
                    raise ValueError("Expected 1920x1080 video")
                yield index, index / fps, frame
                count += 1
                target = first + round(count * step)
            index += 1
        if not count:
            raise ValueError("No readable frame at requested time")
    finally:
        cap.release()
