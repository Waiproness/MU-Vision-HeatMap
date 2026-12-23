"""Select 1080p ROI boxes or export an annotated preview."""
import argparse
import sys
from pathlib import Path

import cv2
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config_loader import Config, DEBUG_DIR, DEFAULT_CONFIG, NAMES, load_config
from src.roi_extractor import save_debug
from src.video_reader import read_video


def main() -> None:
    """Apply all selections together. Cancel a box to retain its previous value."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", required=True, type=Path)
    parser.add_argument("--config", default=DEFAULT_CONFIG, type=Path)
    parser.add_argument("--at", type=float, default=0)
    parser.add_argument("--export-only", action="store_true")
    parser.add_argument("--roi", choices=NAMES, nargs="+", default=NAMES)
    args = parser.parse_args()
    config = load_config(args.config)
    frames = read_video(args.video, config.sample_fps, start=args.at)
    try:
        _, _, frame = next(frames)
    finally:
        frames.close()
    if not args.export_only:
        data = config.model_dump(mode="json")
        for name in args.roi:
            window = f"Select {name} - Enter to confirm, C to skip"
            cv2.namedWindow(window, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(window, 1280, 720)
            try:
                x, y, w, h = cv2.selectROI(window, frame, showCrosshair=True)
            finally:
                cv2.destroyWindow(window)
            if w and h:
                data["rois"][name] = [x, y, x + w, y + h]
        config = Config.model_validate(data)
        temp = args.config.with_suffix(".yaml.tmp")
        temp.write_text(yaml.safe_dump(data, sort_keys=False, default_flow_style=None),
                        encoding="utf-8")
        temp.replace(args.config)
    path = DEBUG_DIR / "debug_roi.png"
    save_debug(path, frame, config.rois)
    print(path)


if __name__ == "__main__":
    main()
