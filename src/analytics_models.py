"""Pydantic schema for match-level tactical analytics."""
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from .exporter import Kill, Player

Team = Literal["team_a", "team_b"]
Count = Annotated[int, Field(ge=0)]
Seconds = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Percentage = Annotated[float, Field(ge=0, le=100)]
Coordinate = Annotated[float, Field(ge=0, le=1)]


class MatchMeta(BaseModel):
    """Identify the match and its trade window."""

    match_id: str
    map: str
    total_rounds: Count
    trade_window_sec: Seconds


class TeamStats(BaseModel):
    """Aggregate observed events for one team."""

    team: Team
    total_kills: Count = 0
    total_deaths: Count = 0
    first_bloods: Count = 0
    first_deaths: Count = 0
    trade_kills: Count = 0
    traded_deaths: Count = 0
    trade_efficiency_pct: Percentage = 0
    headshot_rate_pct: Percentage = 0


class PlayerStats(BaseModel):
    """Aggregate observed events for one player on one team."""

    name: str
    agent: str | None
    team: Team
    kills: Count = 0
    deaths: Count = 0
    kd_ratio: Annotated[float, Field(ge=0, allow_inf_nan=False)] | None = None
    first_bloods: Count = 0
    first_deaths: Count = 0
    trade_kills: Count = 0
    traded_deaths: Count = 0
    headshot_kills: Count = 0
    headshot_rate_pct: Percentage = 0


class EnrichedKill(Kill):
    """Original kill with opening and trade annotations."""

    is_first_blood: bool = False
    is_trade: bool = False
    traded_for_victim: Player | None = None
    trade_delay_sec: Seconds | None = None


class RoundSummary(BaseModel):
    """Opening identities and annotated kills for one round."""

    round_number: int = Field(gt=0)
    first_blood: Player | None = None
    first_death: Player | None = None
    trade_count: Count = 0
    kills_enriched: list[EnrichedKill] = Field(default_factory=list)


class HeatmapPoint(BaseModel):
    """Observed position in normalized minimap coordinates."""

    x: Coordinate
    y: Coordinate
    timestamp: Seconds
    round_number: int = Field(gt=0)
    team: Team
    agent: str = Field(min_length=1)


class HeatmapData(BaseModel):
    """Points grouped by team and agent, with an overall sample-count grid."""

    points_by_team: dict[Team, dict[str, list[HeatmapPoint]]] = Field(default_factory=dict)
    grid_size: int = Field(gt=0)
    density_grid: list[list[Count]] = Field(default_factory=list)

    def compute_density_grid(self, size: int, *, team: Team | None = None,
                             agent: str | None = None) -> list[list[int]]:
        """Count samples in grid[y][x], optionally filtering by team and agent."""
        if size < 1:
            raise ValueError("grid size must be positive")
        grid = [[0] * size for _ in range(size)]
        for team_name, agents in self.points_by_team.items():
            if team is not None and team != team_name:
                continue
            for agent_name, points in agents.items():
                if agent is not None and agent != agent_name:
                    continue
                for point in points:
                    x = min(size - 1, int(point.x * size))
                    y = min(size - 1, int(point.y * size))
                    grid[y][x] += 1
        return grid


class AnalyticsSummary(BaseModel):
    """Validated analytics document for one match."""

    match_meta: MatchMeta
    teams: list[TeamStats]
    players: list[PlayerStats]
    rounds: list[RoundSummary]
    heatmap: HeatmapData

    def save(self, path: Path) -> None:
        """Validate the complete payload and publish JSON atomically."""
        validated = AnalyticsSummary.model_validate(self.model_dump())
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
            draft = Path(temporary.name)
        try:
            draft.write_text(validated.model_dump_json(indent=2) + "\n", encoding="utf-8")
            draft.replace(path)
        finally:
            draft.unlink(missing_ok=True)
