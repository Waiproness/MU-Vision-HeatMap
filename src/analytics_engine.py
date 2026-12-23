"""Calculate tactical statistics from Phase 1 and Phase 2 match events."""
from collections import defaultdict
from decimal import Decimal

from .analytics_models import (
    AnalyticsSummary, EnrichedKill, HeatmapData, HeatmapPoint, MatchMeta,
    PlayerStats, RoundSummary, Team, TeamStats,
)
from .exporter import Kill, Match, Player, Round

DEFAULT_TRADE_WINDOW = 5.0
DEFAULT_GRID_SIZE = 20


def player_key(player: Player) -> tuple[Team, str]:
    """Combine OCR names that differ only in case or spacing on the same team."""
    return player.team, " ".join(player.name.casefold().split())


def percentage(count: int, total: int) -> float:
    """Return a percentage rounded to two decimals, with zero for an empty set."""
    return round(100 * count / total, 2) if total else 0.0


def summarize_round(events: Round, window: Decimal) -> RoundSummary:
    """Credit one unmatched teammate death per revenge kill within the window."""
    result = RoundSummary(round_number=events.round_number)
    # The requested revenge must target the original attacker and come from
    # the original victim's team. Each death can be credited only once.
    pending: dict[tuple[Team, str, Team], list[Kill]] = defaultdict(list)
    for index, kill in enumerate(sorted(events.kills, key=lambda event: event.timestamp)):
        enriched = EnrichedKill(**kill.model_dump(), is_first_blood=index == 0)
        if enriched.is_first_blood:
            result.first_blood, result.first_death = kill.killer, kill.victim
        if kill.killer.team != kill.victim.team:
            revenge_key = (*player_key(kill.victim), kill.killer.team)
            candidates = pending.get(revenge_key, [])
            for i in range(len(candidates) - 1, -1, -1):
                previous = candidates[i]
                delay = Decimal(str(kill.timestamp)) - Decimal(str(previous.timestamp))
                if delay > window:
                    break
                if player_key(kill.killer) == player_key(previous.victim):
                    continue
                enriched.is_trade = True
                enriched.traded_for_victim = previous.victim
                enriched.trade_delay_sec = float(round(delay, 2))
                result.trade_count += 1
                candidates.pop(i)
                break
            pending[(*player_key(kill.killer), kill.victim.team)].append(kill)
        result.kills_enriched.append(enriched)
    return result


def analyze_match(match: Match, trade_window_sec: float = DEFAULT_TRADE_WINDOW,
                  grid_size: int = DEFAULT_GRID_SIZE) -> AnalyticsSummary:
    """Aggregate rounds, players, teams and minimap samples from a validated match."""
    meta = MatchMeta(match_id=match.match_id, map=match.map, total_rounds=len(match.rounds),
                     trade_window_sec=trade_window_sec)
    heatmap = HeatmapData(grid_size=grid_size)
    window = Decimal(str(meta.trade_window_sec))
    players: dict[tuple[Team, str], PlayerStats] = {}
    teams = {team: TeamStats(team=team) for team in ("team_a", "team_b")}
    headshots: dict[Team, int] = defaultdict(int)
    rounds = []

    def player_stats(player: Player) -> PlayerStats:
        """Get the player's row and fill agent when first observed."""
        key = player_key(player)
        if key not in players:
            players[key] = PlayerStats(name=player.name, agent=player.agent, team=player.team)
        row = players[key]
        if row.agent is None:
            row.agent = player.agent
        return row

    for events in match.rounds:
        summary = summarize_round(events, window)
        rounds.append(summary)
        for kill in summary.kills_enriched:
            killer, victim = player_stats(kill.killer), player_stats(kill.victim)
            kt, vt = teams[killer.team], teams[victim.team]
            killer.kills += 1
            victim.deaths += 1
            kt.total_kills += 1
            vt.total_deaths += 1
            if kill.is_headshot:
                killer.headshot_kills += 1
                headshots[killer.team] += 1
            if kill.is_first_blood:
                killer.first_bloods += 1
                victim.first_deaths += 1
                kt.first_bloods += 1
                vt.first_deaths += 1
            if kill.traded_for_victim is not None:
                killer.trade_kills += 1
                kt.trade_kills += 1
                traded = player_stats(kill.traded_for_victim)
                traded.traded_deaths += 1
                teams[traded.team].traded_deaths += 1
        for position in events.positions:
            point = HeatmapPoint(**position.model_dump(exclude={"confidence"}),
                                 round_number=events.round_number)
            heatmap.points_by_team.setdefault(point.team, {}).setdefault(point.agent, []).append(point)

    for player in players.values():
        player.kd_ratio = round(player.kills / player.deaths, 2) if player.deaths else None
        player.headshot_rate_pct = percentage(player.headshot_kills, player.kills)
    for team in teams.values():
        team.trade_efficiency_pct = percentage(team.traded_deaths, team.total_deaths)
        team.headshot_rate_pct = percentage(headshots[team.team], team.total_kills)
    heatmap.density_grid = heatmap.compute_density_grid(heatmap.grid_size)
    return AnalyticsSummary(match_meta=meta, teams=list(teams.values()),
                            players=[players[key] for key in sorted(players)],
                            rounds=rounds, heatmap=heatmap)
