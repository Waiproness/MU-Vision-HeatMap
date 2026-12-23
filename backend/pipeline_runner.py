"""Run the existing CLI engine in a worker thread with sample-based progress."""
import math
import shutil
from collections.abc import Callable
from pathlib import Path
from threading import Event
from typing import BinaryIO

import cv2

from src.analytics_engine import analyze_match
from src.config_loader import ROOT, Config

JOBS = ROOT / "output/jobs"
MAPS = ROOT / "assets/minimaps"
Progress = Callable[[float, str, int, int], None]


def save_upload(source: BinaryIO, folder: Path) -> None:
    """Validate an MP4 container and stream it to an isolated job directory."""
    header = source.read(12)
    if header[4:8] != b"ftyp" or header[8:12] == b"qt  ":
        raise ValueError("Select a valid MP4 video.")
    folder.mkdir(parents=True)
    path = folder / "input.mp4"
    try:
        with path.open("xb") as dest:
            dest.write(header)
            shutil.copyfileobj(source, dest, length=1024 * 1024)
        cap = cv2.VideoCapture(str(path))
        try:
            if not cap.isOpened() or not cap.grab():
                raise ValueError("Cannot decode this MP4 video.")
            if (cap.get(cv2.CAP_PROP_FRAME_WIDTH), cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) != (1920, 1080):
                raise ValueError("Select a 1920 × 1080 MP4 video.")
        finally:
            cap.release()
    except Exception:
        path.unlink(missing_ok=True)
        folder.rmdir()
        raise


def sample_count(path: Path, rate: float, seconds: float | None) -> int:
    """Count scheduled sample indices using the reader's rounding and exclusive end."""
    cap = cv2.VideoCapture(str(path))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if not math.isfinite(fps) or fps <= 0 or frames < 1:
            raise ValueError("Missing frame count or frame rate. Re-export the MP4 at constant FPS.")
        step = max(1.0, fps / rate)
        end = min(frames, seconds * fps) if seconds is not None else frames
        count = max(1, math.ceil(end / step))
        while count > 1 and round((count - 1) * step) >= end:
            count -= 1
        return count
    finally:
        cap.release()


def run_pipeline(folder: Path, config: Config, match_id: str, map_name: str,
                 enable_minimap: bool, max_seconds: float | None, trade_window: float,
                 on_progress: Progress, cancel: Event | None = None) -> dict[str, str]:
    """Report real completed samples, then publish both documents for this job."""
    def checkpoint() -> None:
        if cancel is not None and cancel.is_set():
            raise InterruptedError("Analysis cancelled.")

    checkpoint()
    path = folder / "input.mp4"
    model = ROOT / config.minimap_tracker.model_path if enable_minimap else None
    if model and not model.is_file():
        raise ValueError("YOLO weights missing. Train the minimap model or turn off Minimap YOLO.")
    total = sample_count(path, config.sample_fps, max_seconds)
    on_progress(0, "Loading OCR and YOLO" if model else "Loading OCR", 0, total)
    from main import process_video

    processed = 0
    stage = "Extracting killfeed and minimap" if model else "Extracting killfeed"

    def sampled() -> None:
        """Reserve the final five percent for analytics and file writes."""
        nonlocal processed
        processed += 1
        on_progress(min(95, 95 * processed / total), stage, processed, total)

    match = process_video(path, config, max_seconds, match_id, map_name, model,
                          on_sample=sampled, checkpoint=checkpoint)
    checkpoint()
    if processed != total:
        raise ValueError(f"Video ended unexpectedly ({processed} of {total} samples). Check the MP4.")
    match.source_video = path.relative_to(ROOT).as_posix()
    on_progress(96, "Running tactical analytics", processed, total)
    summary = analyze_match(match, trade_window)
    checkpoint()
    on_progress(99, "Saving results", processed, total)
    match.save(folder / "match_events.json")
    summary.save(folder / "analytics_summary.json")
    return {name: (folder / f"{name}.json").relative_to(ROOT).as_posix()
            for name in ("match_events", "analytics_summary")}
