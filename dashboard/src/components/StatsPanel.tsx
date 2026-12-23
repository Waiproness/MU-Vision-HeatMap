import { useState } from "react";
import {
  ChartColumn,
  ArrowUpDown,
  ArrowDown,
  ArrowUp,
  Users,
} from "lucide-react";
import { teams, colors, type Stats, type Game, key } from "../types";
const columns = [
  ["name", "Player"],
  ["agent", "Agent"],
  ["team", "Team"],
  ["kd_ratio", "K/D"],
  ["first_bloods", "FB"],
  ["first_deaths", "FD"],
  ["trade_kills", "Trades"],
  ["headshot_rate_pct", "HS%"],
] as const;
const metrics = [
  ["first_bloods", "First bloods"],
  ["trade_efficiency_pct", "Trade efficiency"],
  ["headshot_rate_pct", "Headshot rate"],
] as const;
export function Comparison({ data }: { data: Game }) {
  return (
    <section className="panel comparison">
      <h2>
        <ChartColumn />
        Team comparison
      </h2>
      <div className="p-5">
        <div className="flex justify-between">
          {teams.map((t, i) => (
            <strong
              className="flex items-center gap-2"
              key={t}
              style={{ color: colors[t] }}
            >
              <i />
              Team {"AB"[i]}
            </strong>
          ))}
        </div>
        {metrics.map(([k, name]) => {
          const [a, b] = teams.map(
            (t) => data.teams.find((v) => v.team === t)?.[k] ?? 0,
          );
          const fmt = (n: number) =>
            k === "first_bloods" ? n : Math.round(n * 10) / 10 + "%";
          return (
            <div className="metric" key={k}>
              <div className="flex items-center justify-between">
                <b>{fmt(a)}</b>
                {name}
                <b>{fmt(b)}</b>
              </div>
              <div className="flex gap-1">
                <span
                  style={{ width: (a + b ? (a / (a + b)) * 100 : 0) + "%" }}
                />
                <span
                  style={{ width: (a + b ? (b / (a + b)) * 100 : 0) + "%" }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
export function StatsPanel({ players }: { players: Stats[] }) {
  const [sort, setSort] = useState<keyof Stats>("kd_ratio"),
    [dir, setDir] = useState(-1);
  const rows = [...players].sort((a, b) => {
    const x = a[sort],
      y = b[sort];
    return x == null
      ? Number(y != null)
      : y == null
        ? -1
        : dir *
          (typeof x === "number" ? x - Number(y) : x.localeCompare(String(y)));
  });
  return (
    <section className="panel stats">
      <h2>
        <Users />
        Player statistics
      </h2>
      <div className="overflow-auto">
        <table>
          <thead>
            <tr>
              {columns.map(([k, n]) => {
                const Icon =
                  k === sort ? (dir === 1 ? ArrowUp : ArrowDown) : ArrowUpDown;
                return (
                  <th
                    key={k}
                    aria-sort={
                      k === sort
                        ? dir === 1
                          ? "ascending"
                          : "descending"
                        : undefined
                    }
                  >
                    <button
                      className={k === sort ? "active" : undefined}
                      onClick={() => {
                        setSort(k);
                        setDir(sort === k ? -dir : 1);
                      }}
                    >
                      {n}
                      <Icon />
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {rows.map((p) => (
              <tr key={key(p)}>
                {columns.map(([k]) => (
                  <td key={k}>
                    {k === "team" ? (
                      <span style={{ color: colors[p.team] }}>
                        Team {p.team === "team_a" ? "A" : "B"}
                      </span>
                    ) : k === "kd_ratio" ? (
                      (p.kd_ratio?.toFixed(2) ?? "—")
                    ) : k === "headshot_rate_pct" ? (
                      p[k].toFixed(1) + "%"
                    ) : (
                      (p[k] ?? "—")
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        {!players.length && <p>No player data</p>}
      </div>
    </section>
  );
}
