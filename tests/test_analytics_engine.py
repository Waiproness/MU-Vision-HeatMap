"""Verify tactical statistics and normalized heatmap binning."""
import pytest

from src.analytics_engine import analyze_match
from src.exporter import Kill, Match, Player, PositionEvent, Round

ALPHA = Player(name="Alpha", team="team_a")
ALLY = Player(name="Ally", team="team_a")
BRAVO = Player(name="Bravo", team="team_b")
OTHER = Player(name="Other", team="team_b")


def kill(time: float, killer: Player, victim: Player, hs: bool | None = None) -> Kill:
    """Create an observed kill."""
    return Kill(timestamp=time, killer=killer, victim=victim, is_headshot=hs)


def match(*rounds: Round) -> Match:
    """Build a match using the existing event schema."""
    return Match(match_id="demo", map="Ascent", source_video="demo.mp4", rounds=list(rounds))


def test_first_blood_and_death() -> None:
    """Sort kills per round and count both opening roles."""
    summary = analyze_match(match(
        Round(round_number=4, kills=[kill(4, ALLY, OTHER), kill(2, BRAVO, ALPHA, True)]),
        Round(round_number=5, kills=[kill(10, ALPHA, BRAVO, False)]),
    ))
    first, second = summary.rounds
    assert first.first_blood == BRAVO and first.first_death == ALPHA
    assert [item.is_first_blood for item in first.kills_enriched] == [True, False]
    assert second.first_blood == ALPHA and second.first_death == BRAVO
    players = {player.name: player for player in summary.players}
    assert players["Alpha"].first_bloods == players["Alpha"].first_deaths == 1
    assert players["Bravo"].headshot_rate_pct == 100


@pytest.mark.parametrize(("delay", "victim", "is_trade"), [
    (0, BRAVO, True), (5, BRAVO, True), (5.01, BRAVO, False), (3, OTHER, False),
])
def test_trade_window(delay: float, victim: Player, is_trade: bool) -> None:
    """A trade must kill the original attacker within the inclusive window."""
    summary = analyze_match(match(Round(round_number=1, kills=[
        kill(1.2, BRAVO, ALPHA), kill(1.2 + delay, ALLY, victim),
    ])))
    trade = summary.rounds[0].kills_enriched[1]
    assert trade.is_trade is is_trade
    assert trade.traded_for_victim == (ALPHA if is_trade else None)
    assert trade.trade_delay_sec == (delay if is_trade else None)
    team = next(row for row in summary.teams if row.team == "team_a")
    assert team.trade_kills == team.traded_deaths == int(is_trade)
    assert team.trade_efficiency_pct == 100 * int(is_trade)


def test_empty_and_heatmap_edges() -> None:
    """Accept empty matches and place exact right/bottom edges in the last cell."""
    empty = analyze_match(match(), grid_size=2)
    assert empty.match_meta.total_rounds == 0
    assert empty.heatmap.density_grid == [[0, 0], [0, 0]]
    assert all(team.trade_efficiency_pct == 0 for team in empty.teams)
    summary = analyze_match(match(
        Round(round_number=1),
        Round(round_number=2, positions=[
            PositionEvent(timestamp=1, agent="jett", team="team_a", x=1, y=0, confidence=.9),
            PositionEvent(timestamp=2, agent="jett", team="team_b", x=0, y=1, confidence=.8),
        ]),
    ), grid_size=2)
    assert summary.rounds[0].first_blood is None
    assert summary.heatmap.density_grid == [[0, 1], [1, 0]]
    assert summary.heatmap.compute_density_grid(2, team="team_a", agent="jett") == [[0, 1], [0, 0]]
    assert summary.heatmap.points_by_team["team_a"]["jett"][0].round_number == 2


def test_only_latest_death_credited_and_no_cross_round_trade() -> None:
    """One revenge kill credits one teammate and prior rounds cannot carry over."""
    third = Player(name="Third", team="team_a")
    summary = analyze_match(match(
        Round(round_number=1, kills=[
            kill(1, BRAVO, ALPHA), kill(2, BRAVO, ALLY),
            kill(3, third, BRAVO), kill(4, OTHER, third),
        ]),
        Round(round_number=2, kills=[kill(5, ALPHA, OTHER)]),
    ))
    assert summary.rounds[0].kills_enriched[2].traded_for_victim == ALLY
    assert summary.rounds[0].kills_enriched[3].traded_for_victim == BRAVO
    assert summary.rounds[0].trade_count == 2
    players = {player.name: player for player in summary.players}
    assert players["Ally"].traded_deaths == 1
    assert players["Alpha"].traded_deaths == 0
    assert players["Third"].trade_kills == 1
    assert players["Third"].kd_ratio == 1
    assert summary.rounds[1].trade_count == 0
