"""Export clean minimap crops with weak or missing YOLO detections."""
import argparse
import math
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config_loader import DEFAULT_CONFIG, ROOT, load_config
from src.minimap_tracker import MinimapTracker
from src.roi_extractor import extract
from src.video_reader import read_video

LOW, HIGH = 0.25, 0.55


def hard_frame(confidences: list[float], expected: int) -> bool:
    """Select frames with few detections or any borderline detection."""
    return len(confidences) < expected or any(LOW <= score <= HIGH for score in confidences)


def main() -> None:
    """Scan a configurable part of a 1080p VOD and export PNGs for labeling."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "datasets/real_hard_frames")
    parser.add_argument("--expected-count", type=int, default=10,
                        help="Minimum visible agents for this segment. Use 0 for confidence-only sampling.")
    parser.add_argument("--start", type=float, default=0)
    parser.add_argument("--max-seconds", type=float, help="Duration to scan from --start")
    parser.add_argument("--sample-fps", type=float, default=1)
    args = parser.parse_args()
    if not 0 <= args.expected_count <= 10:
        parser.error("--expected-count must be between 0 and 10.")
    if not math.isfinite(args.sample_fps) or args.sample_fps <= 0:
        parser.error("--sample-fps must be positive.")
    if not math.isfinite(args.start) or args.start < 0:
        parser.error("--start must be non-negative.")
    if args.max_seconds is not None and (not math.isfinite(args.max_seconds) or args.max_seconds <= 0):
        parser.error("--max-seconds must be positive.")

    config = load_config(args.config)
    tracker = MinimapTracker(config.minimap_tracker, args.model)
    if tracker.model is None:
        parser.error("Minimap YOLO weights are missing. Pass --model or train the configured model.")
    end = args.start + args.max_seconds if args.max_seconds is not None else None
    output = args.output / args.video.stem
    scanned = saved = 0
    for index, timestamp, frame in read_video(args.video, args.sample_fps, end, args.start):
        crop = extract(frame, config.rois)["minimap"]
        result = tracker.model.predict(crop, conf=LOW, iou=config.minimap_tracker.iou_threshold,
                                       verbose=False)[0]
        confidences = result.boxes.conf.cpu().tolist()
        scanned += 1
        if not hard_frame(confidences, args.expected_count):
            continue
        output.mkdir(parents=True, exist_ok=True)
        ok, png = cv2.imencode(".png", crop)
        if not ok:
            raise OSError(f"Could not encode minimap at frame {index}.")
        (output / f"frame_{index:08d}_{round(timestamp * 1000):09d}ms.png").write_bytes(png.tobytes())
        saved += 1
    print(f"Selected {saved}/{scanned} samples -> {output}")


if __name__ == "__main__":
    main()
