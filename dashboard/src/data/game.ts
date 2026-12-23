import {
  key,
  teams,
  type Events,
  type Game,
  type Kill,
  type Player,
  type Position,
  type Round,
  type Stats,
  type Summary,
} from "../types";

function enrich(raw: Events["rounds"][number]["kills"]): Kill[] {
  const sorted = [...raw].sort((a, b) => a.timestamp - b.timestamp);
  const used = new Set<number>();
  return sorted.map((k, i) => {
    const result: Kill = {
      ...k,
      is_first_blood: i === 0,
      is_trade: false,
      traded_for_victim: null,
      trade_delay_sec: null,
    };
    for (let j = i - 1; j >= 0; j--) {
      const prev = sorted[j],
        delay = k.timestamp - prev.timestamp;
      if (delay > 5 + 1e-9) break;
      if (
        !used.has(j) &&
        k.killer.team !== k.victim.team &&
        key(prev.killer) === key(k.victim) &&
        prev.victim.team === k.killer.team &&
        key(prev.victim) !== key(k.killer)
      ) {
        used.add(j);
        return {
          ...result,
          is_trade: true,
          traded_for_victim: prev.victim,
          trade_delay_sec: Math.round(delay * 100) / 100,
        };
      }
    }
    return result;
  });
}
function calculate(rounds: Round[]) {
  const rows = new Map<string, Stats>();
  function get(p: Player) {
    const id = key(p);
    if (!rows.has(id))
      rows.set(id, {
        ...p,
        agent: p.agent ?? null,
        kills: 0,
        deaths: 0,
        first_bloods: 0,
        first_deaths: 0,
        trade_kills: 0,
        traded_deaths: 0,
        headshot_kills: 0,
        kd_ratio: null,
        headshot_rate_pct: 0,
      });
    const row = rows.get(id)!;
    row.agent ??= p.agent ?? null;
    return row;
  }
  for (const r of rounds)
    for (const k of r.kills) {
      const a = get(k.killer),
        b = get(k.victim);
      a.kills++;
      b.deaths++;
      if (k.is_headshot) a.headshot_kills++;
      if (k.is_first_blood) {
        a.first_bloods++;
        b.first_deaths++;
      }
      if (k.is_trade && k.traded_for_victim) {
        a.trade_kills++;
        get(k.traded_for_victim).traded_deaths++;
      }
    }
  const players = [...rows.values()];
  for (const p of players) {
    p.kd_ratio = p.deaths ? p.kills / p.deaths : null;
    p.headshot_rate_pct = (100 * p.headshot_kills) / (p.kills || 1);
  }
  return {
    players,
    teams: teams.map((team) => {
      const members = players.filter((p) => p.team === team);
      const sum = (
        field:
          | "kills"
          | "deaths"
          | "first_bloods"
          | "first_deaths"
          | "trade_kills"
          | "traded_deaths"
          | "headshot_kills",
      ) => members.reduce((n, p) => n + p[field], 0);
      return {
        team,
        total_kills: sum("kills"),
        total_deaths: sum("deaths"),
        first_bloods: sum("first_bloods"),
        first_deaths: sum("first_deaths"),
        trade_kills: sum("trade_kills"),
        traded_deaths: sum("traded_deaths"),
        trade_efficiency_pct:
          (100 * sum("traded_deaths")) / (sum("deaths") || 1),
        headshot_rate_pct: (100 * sum("headshot_kills")) / (sum("kills") || 1),
      };
    }),
  };
}
export function game(events?: Events, summary?: Summary): Game {
  const meta = events ?? summary!.match_meta;
  const positions = new Map<number, Position[]>();
  if (summary)
    for (const group of Object.values(summary.heatmap.points_by_team))
      for (const list of Object.values(group ?? {}))
        for (const p of list) {
          if (!positions.has(p.round_number)) positions.set(p.round_number, []);
          positions.get(p.round_number)!.push(p);
        }
  const raw = new Map(events?.rounds.map((r) => [r.round_number, r]));
  const rounds: Round[] = summary
    ? summary.rounds.map((r) => ({
        round_number: r.round_number,
        kills: r.kills_enriched,
        positions: raw.get(r.round_number)?.positions.length
          ? raw.get(r.round_number)!.positions
          : (positions.get(r.round_number) ?? []),
      }))
    : events!.rounds.map((r) => ({ ...r, kills: enrich(r.kills) }));
  for (const r of rounds) {
    r.positions.sort((a, b) => a.timestamp - b.timestamp);
    r.kills.sort((a, b) => a.timestamp - b.timestamp);
  }
  return {
    id: meta.match_id,
    map: meta.map,
    rounds,
    ...(summary
      ? { teams: summary.teams, players: summary.players }
      : calculate(rounds)),
  };
}
