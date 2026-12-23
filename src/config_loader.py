"""Validated 1080p configuration shared by both CLIs."""
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "configs/valorant_1080p.yaml"
DEBUG_DIR = ROOT / "output/debug_frames"
NAMES = ("minimap", "killfeed", "round_timer", "score_left", "score_right")
Box = tuple[StrictInt, StrictInt, StrictInt, StrictInt]


class MinimapConfig(BaseModel):
    """Model location and YOLO thresholds shared with the calibrator."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    model_path: Path = Path("models/minimap_yolov8n.pt")
    conf_threshold: float = Field(default=.45, ge=0, le=1)
    iou_threshold: float = Field(default=.45, ge=0, le=1)


class Config(BaseModel):
    """Sampling options and exclusive-end pixel bounds."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    sample_fps: float = Field(gt=0)
    kill_cooldown_sec: float = Field(ge=0)
    rois: dict[str, Box]
    minimap_tracker: MinimapConfig = Field(default_factory=MinimapConfig)

    @field_validator("rois")
    @classmethod
    def check_boxes(cls, boxes: dict[str, Box]) -> dict[str, Box]:
        """Require all five usable crops within the frame."""
        if set(boxes) != set(NAMES):
            raise ValueError(f"Expected ROIs: {NAMES}")
        for name, (x, y, right, bottom) in boxes.items():
            if not (0 <= x < right <= 1920 and 0 <= y < bottom <= 1080):
                raise ValueError(f"Invalid bounds for {name}")
        return boxes


def load_config(path: Path = DEFAULT_CONFIG) -> Config:
    """Read UTF-8 YAML and reject invalid values."""
    return Config.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
