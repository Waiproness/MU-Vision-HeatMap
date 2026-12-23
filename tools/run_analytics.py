"""Read match events and export a tactical summary without opening the VOD."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.analytics_engine import DEFAULT_GRID_SIZE, DEFAULT_TRADE_WINDOW, analyze_match
from src.analytics_models import AnalyticsSummary
from src.exporter import Match


def print_summary(summary: AnalyticsSummary) -> None:
    """Print team and player tables with counts and percentages."""
    meta = summary.match_meta
    print(f"{meta.match_id} | {meta.map} | {meta.total_rounds} rounds | {meta.trade_window_sec:g}s trade window")
    print(f"{'Team':<8} {'Kills':>5} {'Deaths':>6} {'FB':>4} {'FD':>4} {'Trades':>6} "
          f"{'Traded':>6} {'Trade %':>8} {'HS %':>7}")
    for team in summary.teams:
        print(f"{team.team:<8} {team.total_kills:>5} {team.total_deaths:>6} "
              f"{team.first_bloods:>4} {team.first_deaths:>4} {team.trade_kills:>6} "
              f"{team.traded_deaths:>6} {team.trade_efficiency_pct:>8.2f} "
              f"{team.headshot_rate_pct:>7.2f}")
    if summary.players:
        width = max(len("Player"), *(len(player.name) for player in summary.players))
        print(f"\n{'Player':<{width}} {'Team':<8} {'K':>4} {'D':>4} {'K/D':>6} "
              f"{'FB':>4} {'FD':>4} {'Trades':>6} {'Traded':>6} {'HS %':>7}")
        for player in summary.players:
            kd = "-" if player.kd_ratio is None else f"{player.kd_ratio:.2f}"
            print(f"{player.name:<{width}} {player.team:<8} {player.kills:>4} {player.deaths:>4} "
                  f"{kd:>6} {player.first_bloods:>4} {player.first_deaths:>4} "
                  f"{player.trade_kills:>6} {player.traded_deaths:>6} {player.headshot_rate_pct:>7.2f}")


def main() -> None:
    """Validate input, run analytics, and publish the result."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "output/match_events.json")
    parser.add_argument("--output", type=Path, default=ROOT / "output/analytics_summary.json")
    parser.add_argument("--trade-window", type=float, default=DEFAULT_TRADE_WINDOW)
    parser.add_argument("--grid-size", type=int, default=DEFAULT_GRID_SIZE)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("Output must differ from the match events file")
    try:
        match = Match.model_validate_json(args.input.read_bytes())
        summary = analyze_match(match, args.trade_window, args.grid_size)
        summary.save(args.output)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Analytics error: {exc}\n")
    print_summary(summary)
    print(f"\nAnalytics -> {args.output}")


if __name__ == "__main__":
    main()
