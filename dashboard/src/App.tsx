import { useState, useMemo, useEffect } from "react";
import { Map as MapIcon, Flame, Waypoints } from "lucide-react";
import { HeaderBar } from "./components/HeaderBar";
import {
  FilterSidebar,
  initial,
  type Filters,
} from "./components/FilterSidebar";
import { MinimapCanvas } from "./components/MinimapCanvas";
import { RoundTimeline, Killfeed } from "./components/RoundTimeline";
import { StatsPanel, Comparison } from "./components/StatsPanel";
import { game } from "./data/game";
import { mockData } from "./data/mockData";
import type { Game, Round } from "./types";
const demo = game(mockData);
const begin = (r?: Round) =>
  Math.min(
    r?.positions[0]?.timestamp ?? Infinity,
    r?.kills[0]?.timestamp ?? Infinity,
  );
export default function App() {
  const [data, load] = useState(demo),
    [image, map] = useState<HTMLImageElement>(),
    [f, filter] = useState<Filters>({ ...initial, round: 1 });
  const [time, setTime] = useState(0),
    [speed, setSpeed] = useState(1),
    [playing, play] = useState(false);
  const round = data.rounds.find((r) => r.round_number === f.round);
  const start = round && Number.isFinite(begin(round)) ? begin(round) : 0;
  const end = Math.max(
    start,
    round?.positions.at(-1)?.timestamp ?? 0,
    round?.kills.at(-1)?.timestamp ?? 0,
  );
  const agents = useMemo(
    () =>
      [
        ...new Set(
          data.rounds
            .flatMap((r) => [
              ...r.positions.map((p) => p.agent),
              ...r.kills.flatMap((k) => [k.killer.agent, k.victim.agent]),
            ])
            .filter((s): s is string => !!s),
        ),
      ].sort(),
    [data],
  );
  const rounds = useMemo(() => {
    const matches = (p: { team: string; agent?: string | null }) =>
      (f.team === "all" || p.team === f.team) &&
      (!f.agents.length || f.agents.includes(p.agent ?? ""));
    return (round ? [round] : data.rounds).map((r) => ({
      ...r,
      positions: r.positions.filter(matches),
      kills: r.kills.filter((k) => matches(k.killer) || matches(k.victim)),
    }));
  }, [round, data, f.team, f.agents]);
  function seek(t: number) {
    play(false);
    setTime(t);
  }
  function change(v: Partial<Filters>) {
    if (v.round !== undefined) {
      const r = data.rounds.find((r) => r.round_number === v.round);
      seek(Number.isFinite(begin(r)) ? begin(r) : 0);
    }
    filter((old) => ({ ...old, ...v }));
  }
  function replace(g: Game) {
    load(g);
    const r = g.rounds[0];
    filter({ ...initial, round: r?.round_number ?? 0 });
    seek(Number.isFinite(begin(r)) ? begin(r) : 0);
  }
  useEffect(() => {
    if (!playing) return;
    const origin = performance.now(),
      offset = time;
    let frame = 0;
    function tick(now: number) {
      const t = offset + ((now - origin) * speed) / 1000;
      setTime(Math.min(t, end));
      if (t >= end) play(false);
      else frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing, speed, end]);
  function mode(heat: boolean) {
    change({
      layers: { ...f.layers, heat, positions: !heat, trails: !heat },
      ...(!heat && !round ? { round: data.rounds[0]?.round_number } : {}),
    });
  }
  return (
    <>
      <HeaderBar
        onAnalyze={() => play(false)}
        data={data}
        demo={data === demo}
        onLoad={replace}
        onMap={map}
        reset={() => {
          replace(demo);
          map(undefined);
        }}
      />
      <main>
        <div className="workspace">
          <FilterSidebar
            f={f}
            set={change}
            rounds={data.rounds.map((r) => r.round_number)}
            agents={agents}
          />
          <section className="panel center">
            <h2>
              <MapIcon />
              Tactical map
              <div className="segments ml-auto">
                <button aria-pressed={f.layers.heat} onClick={() => mode(true)}>
                  <Flame />
                  Heatmap
                </button>
                <button
                  aria-pressed={!f.layers.heat && f.layers.positions}
                  onClick={() => mode(false)}
                >
                  <Waypoints />
                  Replay
                </button>
              </div>
            </h2>
            <MinimapCanvas
              rounds={rounds}
              image={image}
              layers={f.layers}
              intensity={f.intensity}
              radius={f.radius}
              time={round ? time : Infinity}
            />
            {round ? (
              <RoundTimeline
                time={time}
                start={start}
                end={end}
                playing={playing}
                speed={speed}
                setSpeed={setSpeed}
                toggle={() => {
                  if (time >= end) setTime(start);
                  if (!playing && !f.layers.positions)
                    change({ layers: { ...f.layers, positions: true } });
                  play(!playing);
                }}
                seek={seek}
                kills={rounds[0].kills}
              />
            ) : (
              <p>Select a round for playback</p>
            )}
          </section>
          <div className="right">
            <Comparison data={data} />
            <Killfeed
              start={start}
              rounds={rounds}
              time={round ? time : Infinity}
              jump={(n, t) => {
                change({
                  round: n,
                  layers: {
                    ...f.layers,
                    heat: false,
                    kills: true,
                    positions: true,
                  },
                });
                seek(t);
              }}
            />
          </div>
        </div>
        <StatsPanel players={data.players} />
      </main>
    </>
  );
}
