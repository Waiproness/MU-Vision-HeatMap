import {
  Play,
  Pause,
  SkipBack,
  SkipForward,
  Crosshair,
  Skull,
  Target,
} from "lucide-react";
import { clock, colors, type Round, type Kill } from "../types";
export function RoundTimeline({
  time,
  start,
  end,
  playing,
  toggle,
  seek,
  speed,
  setSpeed,
  kills,
}: {
  time: number;
  start: number;
  end: number;
  playing: boolean;
  toggle: () => void;
  seek: (t: number) => void;
  speed: number;
  setSpeed: (v: number) => void;
  kills: Kill[];
}) {
  const disabled = end <= start;
  return (
    <div className="timeline">
      <div className="flex items-center gap-3">
        <button aria-label="Start" onClick={() => seek(start)}>
          <SkipBack />
        </button>
        <button
          className="primary"
          disabled={disabled}
          onClick={toggle}
          aria-label={playing ? "Pause" : "Play"}
        >
          {playing ? <Pause /> : <Play />}
        </button>
        <button aria-label="End" onClick={() => seek(end)}>
          <SkipForward />
        </button>
        <div className="scrub flex-1">
          {!disabled &&
            kills.map((k, i) => (
              <i
                key={i}
                style={{
                  left: (100 * (k.timestamp - start)) / (end - start) + "%",
                  background: colors[k.killer.team],
                }}
              />
            ))}
          <input
            type="range"
            aria-label="Round time"
            min={start}
            max={end}
            step="any"
            disabled={disabled}
            value={time}
            onChange={(e) => seek(+e.target.value)}
          />
        </div>
        <span>
          {clock(time - start)} / {clock(end - start)}
        </span>
        <select
          aria-label="Playback speed"
          value={speed}
          onChange={(e) => setSpeed(+e.target.value)}
        >
          {[0.5, 1, 2].map((v) => (
            <option key={v} value={v}>
              {v}x
            </option>
          ))}
        </select>
      </div>
    </div>
  );
}
export function Killfeed({
  rounds,
  time,
  jump,
  start,
}: {
  start: number;
  rounds: Round[];
  time: number;
  jump: (n: number, t: number) => void;
}) {
  const count = rounds.reduce((s, r) => s + r.kills.length, 0);
  return (
    <section className="panel feed">
      <h2>
        <Skull />
        Killfeed<small className="ml-auto">{count} kills</small>
      </h2>
      <div>
        {rounds.map((r) =>
          r.kills.map((k, i) => (
            <button
              key={r.round_number + "-" + i}
              className={time === k.timestamp ? "selected" : ""}
              onClick={() => jump(r.round_number, k.timestamp)}
            >
              <span className="stamp">
                {rounds.length > 1 ? "R" + r.round_number + " · " : ""}
                {clock(k.timestamp - start)}
              </span>
              <div className="grow">
                <div className="flex items-center gap-2">
                  <strong style={{ color: colors[k.killer.team] }}>
                    {k.killer.name}
                  </strong>
                  <Crosshair />
                  <strong style={{ color: colors[k.victim.team] }}>
                    {k.victim.name}
                  </strong>
                  <span className="ml-auto">{k.weapon}</span>
                </div>
                <div className="badges">
                  {k.is_first_blood && <em>FIRST BLOOD</em>}
                  {k.is_trade && (
                    <em className="trade">TRADE +{k.trade_delay_sec}s</em>
                  )}
                  {k.is_headshot && (
                    <em className="headshot">
                      <Target />
                      HEADSHOT
                    </em>
                  )}
                </div>
              </div>
            </button>
          )),
        )}
        {!count && <p>No kills in selection</p>}
      </div>
    </section>
  );
}
