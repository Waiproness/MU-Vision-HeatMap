"""Evaluate a short 1080p VOD with the same pipeline used by main.py."""
import argparse
import sys
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from main import process_video
from src.analytics_engine import analyze_match
from src.config_loader import DEFAULT_CONFIG, load_config
from src.exporter import Kill, PositionEvent
from src.roi_extractor import draw_debug


def main() -> None:
    """Save a separate evaluation run with visual samples and both JSON outputs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--max-seconds", type=float, default=60)
    parser.add_argument("--map", default="unknown")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--minimap-model", type=Path)
    args = parser.parse_args()
    config = load_config(args.config)
    model = args.minimap_model or ROOT / config.minimap_tracker.model_path
    if not args.video.is_file():
        parser.error(f"Missing video: {args.video}")
    if not model.is_file():
        parser.error(f"Missing model: {model}. Run tools/train_minimap_yolo.py first.")
    if not np.isfinite(args.max_seconds) or args.max_seconds <= 0:
        parser.error("--max-seconds must be finite and positive")
    folder = ROOT / "output/debug_eval" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    folder.mkdir(parents=True)
    previous: list[tuple[str, str]] = []
    last_second = -1

    def capture(index: int, time: float, frame: np.ndarray, number: int | None,
                visible: list[Kill], positions: list[PositionEvent]) -> None:
        """Capture once per second plus each change in the visible killfeed."""
        nonlocal last_second, previous
        names = [(kill.killer.name, kill.victim.name) for kill in visible]
        if int(time) == last_second and names == previous:
            return
        previous, last_second = names, int(time)
        round_label = str(number) if number is not None else "pending"
        lines = [f"{time:.3f}s   Frame {index}   Round {round_label}   YOLO: {len(positions)}"]
        for kill in visible:
            lines.append(f"{kill.killer.team} {kill.killer.name}  "
                         f"[{kill.weapon or '?'}]  {kill.victim.team} {kill.victim.name}")
        if not visible:
            lines.append("Killfeed: no readable rows")
        image = draw_debug(frame, config.rois)
        image = cv2.copyMakeBorder(image, 0, 32*len(lines)+12, 0, 0,
                                   cv2.BORDER_CONSTANT, value=(25, 18, 12))
        for i, text in enumerate(lines):
            cv2.putText(image, text, (16, frame.shape[0]+28+i*32),
                        cv2.FONT_HERSHEY_SIMPLEX, .7, (235, 245, 255), 1, cv2.LINE_AA)
        encoded = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 94])[1]
        (folder / f"frame_{index:08d}.jpg").write_bytes(encoded.tobytes())

    match = process_video(args.video, config, args.max_seconds, None, args.map,
                          model, observer=capture)
    match.save(folder / "match_events.json")
    summary = analyze_match(match)
    summary.save(folder / "analytics_summary.json")
    print(f"{len(match.rounds)} rounds, {sum(len(r.kills) for r in match.rounds)} kills, "
          f"{sum(len(r.positions) for r in match.rounds)} positions -> {folder}")


if __name__ == "__main__":
    main()
