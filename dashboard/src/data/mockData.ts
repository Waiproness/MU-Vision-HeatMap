import type { Events, Player } from "../types";
const agents = [
  "Jett",
  "Sova",
  "Omen",
  "Killjoy",
  "KAY/O",
  "Raze",
  "Cypher",
  "Fade",
  "Sage",
  "Breach",
];
const players: Player[] = [
  "Vex",
  "Echo",
  "Nyx",
  "Atlas",
  "Flux",
  "Blaze",
  "Ghost",
  "Reign",
  "Ivy",
  "Knox",
].map((name, i) => ({
  name,
  agent: agents[i],
  team: i < 5 ? "team_a" : "team_b",
}));
const plans = [
  [
    [14, 0, 5],
    [16.1, 6, 0],
    [29, 1, 7],
    [41, 3, 8],
    [54, 9, 1],
    [57.4, 2, 9],
    [72, 4, 6],
  ],
  [
    [11, 5, 1],
    [19, 7, 2],
    [23, 0, 7],
    [37, 9, 3],
    [45, 6, 0],
    [62, 8, 4],
  ],
  [
    [9, 2, 6],
    [18, 1, 8],
    [20.8, 7, 1],
    [33, 4, 5],
    [48, 0, 9],
    [64, 3, 7],
  ],
];
const centers = [
  [0.24, 0.43],
  [0.49, 0.56],
  [0.73, 0.37],
  [0.32, 0.72],
  [0.68, 0.68],
  [0.22, 0.34],
  [0.52, 0.42],
  [0.77, 0.48],
  [0.4, 0.24],
  [0.61, 0.25],
];
export const mockData: Events = {
  match_id: "Apex vs Nova",
  map: "Ascent",
  source_video: "demo",
  rounds: plans.map((plan, r) => {
    const start = r * 100;
    const kills = plan.map(([time, a, b], i) => ({
      timestamp: start + time,
      killer: players[a],
      victim: players[b],
      is_headshot: (i + r) % 3 === 0,
      weapon: ["Vandal", "Phantom", "Operator"][i % 3],
    }));
    const positions = players.flatMap((p, i) => {
      const [x, y] = centers[(i + r * 3) % 10];
      const death = plan.find((k) => k[2] === i)?.[0] ?? 80;
      return Array.from({ length: Math.ceil(death * 3) + 1 }, (_, j) => {
        const t = Math.min(death, j / 3),
          move = Math.max(0, 1 - t / 13);
        return {
          team: p.team,
          agent: p.agent!,
          timestamp: start + t,
          confidence: 0.98,
          x: x + (0.5 - x) * move + 0.03 * Math.sin(t * 0.42 + i),
          y:
            y +
            ((i < 5 ? 0.89 : 0.11) - y) * move +
            0.038 * Math.cos(t * 0.34 + i),
        };
      });
    });
    return { round_number: r + 1, kills, positions };
  }),
};
