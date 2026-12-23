"""Fine-tune YOLOv8n on generated minimaps and publish the best checkpoint."""
import argparse
import shutil
from pathlib import Path

import torch
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    """Select CUDA when available, otherwise train on CPU."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--imgsz", type=int, default=416)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--output", type=Path, default=ROOT / "models/minimap_yolov8n.pt")
    args = parser.parse_args()
    data = ROOT / "datasets/minimap_yolo/data.yaml"
    if not data.is_file():
        parser.error("Run tools/generate_synthetic_minimap.py first")
    if min(args.epochs, args.imgsz, args.batch) < 1:
        parser.error("epochs, imgsz and batch must be positive")
    device = args.device
    if device == "auto":
        device = "0" if torch.cuda.is_available() else "cpu"
    model = YOLO("yolov8n.pt")
    metrics = model.train(data=str(data), epochs=args.epochs, imgsz=args.imgsz, batch=args.batch,
                device=device, project=str(ROOT / "runs"), name="minimap", workers=0,
                fliplr=0, mosaic=0, scale=.15, hsv_h=0, hsv_s=.15, hsv_v=.15, plots=False)
    best = Path(model.trainer.best)
    if not best.is_file():
        raise FileNotFoundError(f"Missing best checkpoint: {best}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    staged = args.output.with_suffix(".pt.tmp")
    shutil.copy2(best, staged)
    staged.replace(args.output)
    box = metrics.box
    print(f"mAP50={box.map50:.4f} mAP50-95={box.map:.4f} "
          f"Precision={box.mp:.4f} Recall={box.mr:.4f}")
    print(f"Best checkpoint: {args.output}")


if __name__ == "__main__":
    main()
