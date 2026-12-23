"""Compose reproducible minimap images and YOLO detection labels."""
import argparse
from pathlib import Path

import cv2
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
SIZE = 400
COLORS = [(100, 225, 55), (240, 185, 40), (45, 45, 245), (15, 130, 255)]


def make_dummy(folder: Path, agents: bool) -> None:
    """Keep test assets in a subfolder outside the killfeed template search."""
    folder.mkdir(parents=True, exist_ok=True)
    if agents:
        for letter in "ABC":
            icon = np.zeros((96, 96, 4), np.uint8)
            cv2.circle(icon, (48, 48), 46, (32, 32, 32, 255), -1)
            cv2.putText(icon, letter, (17, 79), cv2.FONT_HERSHEY_SIMPLEX,
                        2.8, (255, 255, 255, 255), 9, cv2.LINE_AA)
            (folder / f"dummy_{letter}.png").write_bytes(cv2.imencode(".png", icon)[1].tobytes())
    else:
        board = np.full((SIZE, SIZE, 3), 32, np.uint8)
        for x, y in [(30, 40), (235, 80), (60, 260), (245, 225)]:
            cv2.rectangle(board, (x, y), (x+140, y+125), (90, 90, 90), -1)
            cv2.rectangle(board, (x+32, y+35), (x+88, y+80), (50, 50, 50), -1)
        cv2.line(board, (95, 100), (310, 300), (85, 85, 85), 37)
        (folder / "dummy_map.png").write_bytes(cv2.imencode(".png", board)[1].tobytes())


def load_assets(folder: Path, agents: bool, dummy: bool) -> dict[str, np.ndarray]:
    """Load real assets first. Trim icons and premultiply alpha before resizing."""
    images = {}
    for path in sorted(folder.glob("*")):
        if not path.is_file() or path.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
            continue
        if agents and path.suffix.lower() != ".png":
            continue
        image = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
        if image is None:
            raise ValueError(f"Unreadable image: {path}")
        if agents:
            if image.ndim != 3 or image.shape[2] != 4:
                continue
            image = image.astype(np.float32) / np.iinfo(image.dtype).max
            x, y, w, h = cv2.boundingRect((image[:, :, 3] > 0).astype(np.uint8))
            if not w or not h:
                raise ValueError(f"Fully transparent icon: {path}")
            image = image[y:y+h, x:x+w].copy()
            image[:, :, :3] *= image[:, :, 3:] * 255
            if max(w, h) > 108:
                scale = 108 / max(w, h)
                image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        else:
            if image.ndim == 2:
                image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
            if image.shape[2] == 4:
                alpha = image[:, :, 3:].astype(np.float32) / 255
                image = (image[:, :, :3] * alpha + 28 * (1-alpha)).astype(np.uint8)
            image = cv2.resize(image, (SIZE, SIZE), interpolation=cv2.INTER_AREA)
        images[path.stem] = image
    if not images:
        if not dummy:
            raise ValueError(f"No usable images in {folder}. Add assets or pass --create-dummy-assets")
        make_dummy(folder / "dummy", agents)
        return load_assets(folder / "dummy", agents, False)
    return images


def compose(board: np.ndarray, icons: list[np.ndarray],
            rng: np.random.Generator) -> tuple[np.ndarray, list[str]]:
    """Place 1–10 separated team markers, then apply mild capture artifacts."""
    frame = board.copy()
    labels = []
    placed: list[tuple[int, int, int]] = []
    for _ in range(int(rng.integers(1, 11))):
        radius = int(rng.integers(12, 19))
        for _ in range(200):
            x, y = map(int, rng.integers(radius, SIZE-radius, size=2))
            if all((x-a)**2 + (y-b)**2 >= (radius+r+2)**2 for a, b, r in placed):
                break
        else:
            raise RuntimeError("Cannot fit markers on minimap")
        placed.append((x, y, radius))
        cls = int(rng.integers(len(icons)))
        icon = icons[cls]
        color = COLORS[int(rng.integers(len(COLORS)))]
        cv2.circle(frame, (x, y), radius-2, color, 3, cv2.LINE_AA)
        scale = (2*radius-6) / max(icon.shape[:2])
        w, h = [max(1, round(dim * scale)) for dim in icon.shape[1::-1]]
        resized = cv2.resize(icon, (w, h), interpolation=cv2.INTER_AREA)
        left, top = x-w//2, y-h//2
        patch = frame[top:top+h, left:left+w]
        patch[:] = np.clip(resized[:, :, :3] + patch * (1-resized[:, :, 3:]), 0, 255)
        side = 2*radius / SIZE
        labels.append(f"{cls} {x/SIZE:.8f} {y/SIZE:.8f} {side:.8f} {side:.8f}")
    if rng.random() < .35:
        frame = cv2.GaussianBlur(frame, (3, 3), .7)
    pixels = frame.astype(np.float32) * rng.uniform(.82, 1.15)
    if rng.random() < .6:
        pixels += rng.normal(0, 3, frame.shape)
    return np.clip(pixels, 0, 255).astype(np.uint8), labels


def generate(assets: Path, data: Path, count: int, ratio: float, seed: int, dummy: bool) -> None:
    """Regenerate only the reserved synthetic files, leaving other data untouched."""
    if count < 2 or not 0 < ratio < 1:
        raise ValueError("Need at least two images and 0 < val-ratio < 1")
    rng = np.random.default_rng(seed)
    maps = list(load_assets(assets / "minimaps", False, dummy).values())
    agents = load_assets(assets / "agents", True, dummy)
    icons = list(agents.values())
    n_val = max(1, min(count-1, round(count*ratio)))
    for split, size in (("train", count-n_val), ("val", n_val)):
        images, labels = data / "images" / split, data / "labels" / split
        for folder, ext in ((images, "png"), (labels, "txt")):
            folder.mkdir(parents=True, exist_ok=True)
            for old in folder.glob(f"synthetic_*.{ext}"):
                suffix = old.stem.removeprefix("synthetic_")
                if suffix.isdigit() and int(suffix) >= size:
                    old.unlink()
        (data / "labels" / f"{split}.cache").unlink(missing_ok=True)
        for i in range(size):
            image, rows = compose(maps[int(rng.integers(len(maps)))], icons, rng)
            name = f"synthetic_{i:06d}"
            (images / f"{name}.png").write_bytes(cv2.imencode(".png", image)[1].tobytes())
            (labels / f"{name}.txt").write_text("\n".join(rows)+"\n", encoding="ascii")
    config = {"path": data.resolve().as_posix(), "train": "images/train",
              "val": "images/val", "names": list(agents)}
    (data / "data.yaml").write_text(yaml.safe_dump(config, sort_keys=False, allow_unicode=True),
                                    encoding="utf-8")
    print(f"{count-n_val} train, {n_val} val, classes={list(agents)} -> {data}")


def main() -> None:
    """Generate a dataset under datasets/minimap_yolo."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--num-images", type=int, default=1000)
    parser.add_argument("--val-ratio", type=float, default=.2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--create-dummy-assets", action="store_true")
    args = parser.parse_args()
    try:
        generate(ROOT / "assets", ROOT / "datasets/minimap_yolo", args.num_images,
                 args.val_ratio, args.seed, args.create_dummy_assets)
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
