import {
  SlidersHorizontal,
  RotateCcw,
  Flame,
  Users,
  Route,
  Crosshair,
  ChevronDown,
} from "lucide-react";
import { layers, teams, colors, type Team, type Layers } from "../types";
export interface Filters {
  round: number;
  team: Team | "all";
  agents: string[];
  layers: Layers;
  radius: number;
  intensity: number;
}
export const initial: Filters = {
  round: 0,
  team: "all",
  agents: [],
  layers,
  radius: 34,
  intensity: 78,
};
const switches = [
  ["heat", "Heatmap", Flame],
  ["positions", "Agent positions", Users],
  ["trails", "Movement trails", Route],
  ["kills", "Kill markers", Crosshair],
] as const;
export function FilterSidebar({
  f,
  set,
  rounds,
  agents,
}: {
  f: Filters;
  set: (v: Partial<Filters>) => void;
  rounds: number[];
  agents: string[];
}) {
  return (
    <aside className="panel filters">
      <h2>
        <SlidersHorizontal />
        Filters
        <button
          className="ml-auto"
          title="Reset filters"
          aria-label="Reset filters"
          onClick={() => set({ ...initial, round: rounds[0] ?? 0 })}
        >
          <RotateCcw />
        </button>
      </h2>
      <section>
        <label>
          Round
          <select
            value={f.round}
            onChange={(e) => set({ round: +e.target.value })}
          >
            <option value={0}>All Rounds</option>
            {rounds.map((n) => (
              <option key={n} value={n}>
                Round {n}
              </option>
            ))}
          </select>
        </label>
        <div>
          Team
          <div className="segments teams">
            {(["all", ...teams] as const).map((t) => (
              <button
                key={t}
                aria-pressed={f.team === t}
                onClick={() => set({ team: t })}
              >
                {t === "all" ? (
                  "All"
                ) : (
                  <>
                    <i style={{ background: colors[t] }} />
                    {t === "team_a" ? "A" : "B"}
                  </>
                )}
              </button>
            ))}
          </div>
        </div>
        <div>
          Agents
          <details>
            <summary>
              {f.agents.length ? f.agents.length + " selected" : "All agents"}
              <ChevronDown />
            </summary>
            <div className="options">
              <button onClick={() => set({ agents: [] })}>All agents</button>
              {agents.map((a) => (
                <label className="agent-chip flex gap-2" key={a}>
                  <input
                    type="checkbox"
                    checked={f.agents.includes(a)}
                    onChange={() =>
                      set({
                        agents: f.agents.includes(a)
                          ? f.agents.filter((v) => v !== a)
                          : [...f.agents, a],
                      })
                    }
                  />
                  {a}
                </label>
              ))}
            </div>
          </details>
        </div>
      </section>
      <section>
        <h3>Map layers</h3>
        {switches.map(([k, name, Icon]) => (
          <button
            key={k}
            role="switch"
            aria-checked={f.layers[k]}
            className="toggle"
            onClick={() => set({ layers: { ...f.layers, [k]: !f.layers[k] } })}
          >
            <Icon />
            {name}
            <b />
          </button>
        ))}
      </section>
      <section>
        <h3>Heatmap settings</h3>
        {(["intensity", "radius"] as const).map((k) => (
          <label className="capitalize" key={k}>
            {k}
            <span className="float-right">
              {f[k]}
              {k === "radius" ? "px" : "%"}
            </span>
            <input
              disabled={!f.layers.heat}
              type="range"
              min={k === "radius" ? 10 : 0}
              max={100}
              value={f[k]}
              onChange={(e) => set({ [k]: +e.target.value })}
            />
          </label>
        ))}
      </section>
    </aside>
  );
}
