"""Analyze one 1080p VALORANT match locally."""
import argparse
import logging
from collections.abc import Callable
from math import isfinite
from pathlib import Path

import easyocr
import numpy as np
import torch

from src.analytics_engine import DEFAULT_TRADE_WINDOW, analyze_match

from src.config_loader import DEBUG_DIR, DEFAULT_CONFIG, ROOT, Config, load_config
from src.deduplicator import Deduplicator
from src.exporter import Kill, Match, PositionEvent, Round
from src.killfeed_parser import KillfeedParser, read_hud
from src.minimap_tracker import MinimapTracker
from src.roi_extractor import extract, save_debug
from src.round_tracker import RoundTracker, State
from src.video_reader import read_video


FrameObserver = Callable[[int, float, np.ndarray, int | None, list[Kill], list[PositionEvent]], None]


def main() -> None:
    """Stream frames into a match document and save it after successful decoding."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output", type=Path, default=ROOT / "output/match_events.json")
    parser.add_argument("--match-id")
    parser.add_argument("--map", default="unknown")
    parser.add_argument("--max-seconds", type=float)
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--enable-minimap", action="store_true")
    parser.add_argument("--minimap-model", type=Path)
    parser.add_argument("--run-analytics", action="store_true")
    parser.add_argument("--trade-window", type=float, default=DEFAULT_TRADE_WINDOW)
    args = parser.parse_args()
    if not args.video.is_file():
        parser.error(f"Video not found: {args.video}")
    if args.output.resolve() in {args.video.resolve(), args.config.resolve()}:
        parser.error("Output must differ from video and config")
    config = load_config(args.config)
    if args.minimap_model and not args.enable_minimap:
        parser.error("--minimap-model requires --enable-minimap")
    model_path = args.minimap_model or ROOT / config.minimap_tracker.model_path
    if args.output.resolve() == model_path.resolve():
        parser.error("Output must differ from model weights")
    analytics_path = ROOT / "output/analytics_summary.json"
    if args.run_analytics:
        if not isfinite(args.trade_window) or args.trade_window < 0:
            parser.error("--trade-window must be finite and non-negative")
        if analytics_path.resolve() in {path.resolve() for path in
                                       (args.output, args.video, args.config, model_path)}:
            parser.error("Analytics output must differ from events, video, config and model")
    logging.basicConfig(level=logging.INFO if args.debug else logging.WARNING)
    match = process_video(args.video, config, args.max_seconds, args.match_id, args.map,
                          model_path if args.enable_minimap else None, args.debug)
    match.save(args.output)
    print(f"{len(match.rounds)} rounds, {sum(len(r.kills) for r in match.rounds)} kills, "
          f"{sum(len(r.positions) for r in match.rounds)} positions -> {args.output}")
    if args.run_analytics:
        analyze_match(match, args.trade_window).save(analytics_path)
        print(f"Analytics -> {analytics_path}")


def process_video(video: Path, config: Config, max_seconds: float | None,
                  match_id: str | None, map_name: str, model_path: Path | None,
                  debug: bool = False, observer: FrameObserver | None = None,
                  on_sample: Callable[[], None] | None = None,
                  checkpoint: Callable[[], None] | None = None) -> Match:
    """Stream one VOD and optionally deliver annotated samples to the evaluator."""
    torch.set_num_threads(min(4, torch.get_num_threads()))
    reader = easyocr.Reader(["en"], gpu=False, detector=False, verbose=False)
    if checkpoint:
        checkpoint()
    feed = KillfeedParser(reader)
    minimap = MinimapTracker(config.minimap_tracker, model_path) if model_path else None
    tracker = RoundTracker()
    seen = Deduplicator(config.kill_cooldown_sec)
    match = Match(match_id=match_id or video.stem, map=map_name, source_video=str(video))
    current = Round(round_number=1)
    match.rounds.append(current)
    for index, time, frame in read_video(video, config.sample_fps, max_seconds, checkpoint=checkpoint):
        crops = extract(frame, config.rois)
        score, timer = read_hud(reader, crops)
        syncing = tracker.state == State.SYNCING
        number = tracker.update(score, timer)
        if syncing:
            current.round_number = number
        elif current.round_number != number:
            current = Round(round_number=number)
            match.rounds.append(current)
        before = len(current.kills)
        visible = list(feed.parse(crops["killfeed"], time))
        for kill in visible:
            if seen.accept(time, kill.killer.name, kill.victim.name, kill.weapon):
                current.kills.append(kill)
        positions = minimap.track_frame(crops["minimap"], time) if minimap else []
        current.positions.extend(positions)
        if on_sample:
            on_sample()
        if (debug or observer) and minimap and positions:
            crops["minimap"][:] = minimap.draw_debug(crops["minimap"], positions)
        if observer:
            confirmed = None if tracker.state == State.SYNCING else number
            observer(index, time, frame, confirmed, visible, positions)
        if debug:
            if minimap and positions:
                save_debug(DEBUG_DIR / f"minimap_{index:08d}.png", crops["minimap"], {})
            logging.info("%.3fs score=%s timer=%s round=%d kills=%d",
                         time, score, timer, number, len(current.kills) - before)
            if index == 0 or len(current.kills) > before:
                save_debug(DEBUG_DIR / f"frame_{index:08d}.png", frame, config.rois)
    if tracker.state == State.SYNCING:
        logging.warning("No stable score detected. Using round 1.")
    return match


if __name__ == "__main__":
    main()
