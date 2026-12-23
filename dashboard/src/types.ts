import { z } from "zod";
const team = z.enum(["team_a", "team_b"]),
  count = z.int().nonnegative(),
  pct = z.number().min(0).max(100),
  unit = z.number().min(0).max(1);
const id = z.string().min(1),
  player = z.object({ team, name: id, agent: id.nullish() });
const point = z.object({
  team,
  agent: id,
  x: unit,
  y: unit,
  timestamp: z.number().nonnegative(),
});
const kill = z.object({
  timestamp: z.number().nonnegative(),
  killer: player,
  victim: player,
  weapon: z.string().nullish(),
  is_headshot: z.boolean().nullish(),
});
const enriched = kill.extend({
  is_first_blood: z.boolean(),
  is_trade: z.boolean(),
  traded_for_victim: player.nullable(),
  trade_delay_sec: z.number().nonnegative().nullable(),
});
const number = z.int().positive();
export const eventsSchema = z.object({
  match_id: id,
  map: id,
  source_video: z.string(),
  rounds: z.array(
    z.object({
      round_number: number,
      kills: z.array(kill),
      positions: z.array(point.extend({ confidence: unit })).default([]),
    }),
  ),
});
const shared = z.object({
  team,
  first_bloods: count,
  first_deaths: count,
  trade_kills: count,
  traded_deaths: count,
  headshot_rate_pct: pct,
});
export const summarySchema = z.object({
  match_meta: z.object({
    match_id: id,
    map: id,
    total_rounds: count,
    trade_window_sec: z.number().nonnegative(),
  }),
  teams: z.array(
    shared.extend({
      total_kills: count,
      total_deaths: count,
      trade_efficiency_pct: pct,
    }),
  ),
  players: z.array(
    shared.extend({
      name: id,
      agent: id.nullable(),
      kills: count,
      deaths: count,
      kd_ratio: z.number().nonnegative().nullable(),
      headshot_kills: count,
    }),
  ),
  rounds: z.array(
    z.object({
      round_number: number,
      first_blood: player.nullable(),
      first_death: player.nullable(),
      trade_count: count,
      kills_enriched: z.array(enriched),
    }),
  ),
  heatmap: z.object({
    grid_size: number,
    density_grid: z.array(z.array(count)),
    points_by_team: z.partialRecord(
      team,
      z.record(z.string(), z.array(point.extend({ round_number: number }))),
    ),
  }),
});
export type Events = z.infer<typeof eventsSchema>;
export type Summary = z.infer<typeof summarySchema>;
export type Position = z.infer<typeof point>;
export type Player = z.infer<typeof player>;
export type Team = Player["team"];
export type Kill = z.infer<typeof enriched>;
export type Stats = Summary["players"][number];
export interface Round {
  round_number: number;
  positions: Position[];
  kills: Kill[];
}
export interface Game {
  id: string;
  map: string;
  rounds: Round[];
  teams: Summary["teams"];
  players: Stats[];
}
export const teams: Team[] = ["team_a", "team_b"];
export const colors = { team_a: "#27e3d2", team_b: "#ff5777" };
export const layers = {
  heat: true,
  positions: false,
  trails: false,
  kills: true,
};
export type Layers = typeof layers;
export const key = (p: Player) =>
  p.team + "|" + p.name.trim().toLowerCase().replace(/\s+/g, " ");
export const clock = (n: number) =>
  [Math.floor(n / 60), Math.floor(n % 60)]
    .map((v) => String(v).padStart(2, "0"))
    .join(":");
