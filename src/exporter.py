"""Pydantic schema and JSON output."""
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class Player(BaseModel):
    """OCR identity and optional template label."""

    name: str = Field(min_length=1)
    team: Literal["team_a", "team_b"]
    agent: str | None = None


class Kill(BaseModel):
    """First sighting in seconds from the start of the VOD."""

    timestamp: float = Field(ge=0, allow_inf_nan=False)
    killer: Player
    victim: Player
    weapon: str | None = None
    is_headshot: bool | None = None


class PositionEvent(BaseModel):
    """Center of one detected agent relative to the minimap crop."""

    timestamp: float = Field(ge=0, allow_inf_nan=False)
    agent: str = Field(min_length=1)
    team: Literal["team_a", "team_b"]
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    confidence: float = Field(ge=0, le=1)


class Round(BaseModel):
    """One observed round, including rounds without recognized kills."""

    round_number: int = Field(gt=0)
    kills: list[Kill] = Field(default_factory=list)
    positions: list[PositionEvent] = Field(default_factory=list)


class Match(BaseModel):
    """Top-level event document."""

    match_id: str
    map: str
    source_video: str
    rounds: list[Round] = Field(default_factory=list)

    def save(self, path: Path) -> None:
        """Write formatted UTF-8 JSON."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.model_dump_json(indent=2) + "\n", encoding="utf-8")
