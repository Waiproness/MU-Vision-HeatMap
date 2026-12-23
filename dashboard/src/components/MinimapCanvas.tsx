import { useEffect, useMemo, useRef, useState } from "react";
import { colors, type Round, type Position, type Layers } from "../types";
type Ctx = CanvasRenderingContext2D;
type Track = { agent: string; team: Position["team"]; points: Position[] };

function blueprint(c: Ctx) {
  c.fillStyle = "#090d16";
  c.fillRect(0, 0, 600, 600);
  c.strokeStyle = "#14233c";
  c.lineWidth = 0.8;
  for (let i = 0; i <= 600; i += 24) {
    c.beginPath();
    c.moveTo(i, 0);
    c.lineTo(i, 600);
    c.moveTo(0, i);
    c.lineTo(600, i);
    c.stroke();
  }
  const outline =
    "M44 166L95 115H169V85H220L256 49H355L388 82H449V114H496L558 176V277H534V336L496 374V436H442V470H371V501L327 545H249L201 497V469H147L106 428V368L59 321V271H44Z";
  const blocks = [
    "M51 176L104 123H151V163H100V205H51Z",
    "M56 275H109V304H151V358H111V340L56 307Z",
    "M143 174H204V213H176V229H143Z",
    "M179 103H223V129H245V169H204V151H179Z",
    "M232 98L268 62H339L362 85V109H319V94H278L258 114Z",
    "M274 131H319V166H346V208H296V183H274Z",
    "M374 96H436V123H417V160H367V132H374Z",
    "M455 132H490L544 186V214H518L488 184H455Z",
    "M452 230H492V270H475V294H439V249Z",
    "M362 185H401V232H384V275H336V253H353V225H362Z",
    "M518 273H533V324L481 376H451V342H480V319H518Z",
    "M214 199H245V235H271V272H236L211 247Z",
    "M196 280H222V309H250V361H205V338H177V310H196Z",
    "M275 306H317V336H275Z",
    "M352 313H408V351H429V379H388V362H352Z",
    "M123 387H166V411H209V453H158L123 418Z",
    "M253 385H278V416H302V458H245V431H226V402Z",
    "M307 377H351V407H373V431H332V404H307Z",
    "M405 403H483V423H431V455H379V434H405Z",
    "M222 479H265V500H304V481H339V509L316 531H260Z",
  ];
  c.lineJoin = "round";
  const floor = new Path2D(outline);
  c.fillStyle = "#223551";
  c.fill(floor);
  c.lineWidth = 7;
  c.strokeStyle = "#05070b";
  c.stroke(floor);
  c.lineWidth = 2;
  c.strokeStyle = "#6082ad";
  c.stroke(floor);
  c.save();
  c.clip(floor);
  c.strokeStyle = "#324b6b";
  c.lineWidth = 0.6;
  for (let i = 0; i < 600; i += 20) {
    c.beginPath();
    c.moveTo(i, 0);
    c.lineTo(i, 600);
    c.moveTo(0, i);
    c.lineTo(600, i);
    c.stroke();
  }
  for (const [x, y, w, h] of [
    [80, 211, 110, 83],
    [397, 177, 107, 128],
    [260, 248, 72, 108],
    [267, 446, 99, 45],
  ]) {
    c.strokeStyle = "#8290a1";
    c.setLineDash([5, 5]);
    c.strokeRect(x, y, w, h);
    c.setLineDash([]);
  }
  for (const [x, y] of [
    [110, 234],
    [168, 255],
    [420, 210],
    [481, 299],
    [310, 273],
    [250, 285],
    [345, 172],
    [365, 457],
    [175, 375],
    [123, 177],
    [287, 118],
    [445, 315],
    [328, 350],
    [201, 390],
  ]) {
    c.fillStyle = "#172741";
    c.fillRect(x, y, 18, 18);
    c.strokeStyle = "#8392a1";
    c.strokeRect(x, y, 18, 18);
    c.beginPath();
    c.moveTo(x, y);
    c.lineTo(x + 18, y + 18);
    c.moveTo(x + 18, y);
    c.lineTo(x, y + 18);
    c.stroke();
  }
  for (const [x, y] of [
    [116, 314],
    [302, 214],
    [386, 285],
    [265, 463],
    [330, 111],
    [462, 375],
  ])
    for (let i = 0; i < 7; i++) c.strokeRect(x, y + 4 * i, 32, 4);
  for (const d of blocks) {
    const p = new Path2D(d);
    c.fillStyle = "#111c2e";
    c.fill(p);
    c.lineWidth = 5;
    c.strokeStyle = "#091322";
    c.stroke(p);
    c.lineWidth = 1.3;
    c.strokeStyle = "#637287";
    c.stroke(p);
    c.save();
    c.clip(p);
    c.strokeStyle = "#192b45";
    c.lineWidth = 1;
    for (let j = 0; j < 1200; j += 8) {
      c.beginPath();
      c.moveTo(j, 0);
      c.lineTo(j - 600, 600);
      c.stroke();
    }
    c.restore();
  }
  c.restore();
}
function density(points: Position[], radius: number, intensity: number) {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 400;
  const c = canvas.getContext("2d")!,
    bins = new Map<number, number>();
  for (const p of points) {
    const k = Math.round(p.x * 100) + 101 * Math.round(p.y * 100);
    bins.set(k, (bins.get(k) ?? 0) + 1);
  }
  const r = radius * 0.9,
    g = c.createRadialGradient(0, 0, 0, 0, 0, r);
  g.addColorStop(0, "white");
  g.addColorStop(0.55, "rgba(255,255,255,.38)");
  g.addColorStop(1, "transparent");
  c.fillStyle = g;
  for (const [k, n] of bins) {
    c.setTransform(1, 0, 0, 1, (k % 101) * 4, Math.floor(k / 101) * 4);
    c.globalAlpha = 1 - Math.exp(-n * 0.007);
    c.fillRect(-r, -r, 2 * r, 2 * r);
  }
  const img = c.getImageData(0, 0, 400, 400),
    a = img.data;
  const stops = [
    [35, 67, 255],
    [0, 170, 255],
    [0, 241, 165],
    [107, 255, 70],
    [255, 236, 38],
    [255, 103, 15],
    [255, 31, 33],
  ];
  let peak = 1;
  for (let i = 3; i < a.length; i += 4) peak = Math.max(peak, a[i]);
  for (let i = 0; i < a.length; i += 4) {
    const v = Math.min(1, ((a[i + 3] / peak) * intensity) / 72),
      t = v * 6,
      j = Math.min(5, Math.floor(t));
    for (let q = 0; q < 3; q++)
      a[i + q] = stops[j][q] + (stops[j + 1][q] - stops[j][q]) * (t - j);
    a[i + 3] = Math.min(212, v * 560);
  }
  c.putImageData(img, 0, 0);
  return canvas;
}
function at(track: Track, time: number) {
  const a = track.points;
  let lo = 0,
    hi = a.length;
  while (lo < hi) {
    const m = (lo + hi) >> 1;
    if (a[m].timestamp <= time) lo = m + 1;
    else hi = m;
  }
  const p = a[lo - 1],
    next = a[lo];
  if (!p || time - p.timestamp > 1.5) return;
  if (!next || next.timestamp - p.timestamp > 1.5) return p;
  const f = (time - p.timestamp) / (next.timestamp - p.timestamp);
  return { ...p, x: p.x + (next.x - p.x) * f, y: p.y + (next.y - p.y) * f };
}
export function MinimapCanvas({
  rounds,
  time,
  image,
  layers,
  radius,
  intensity,
}: {
  rounds: Round[];
  time: number;
  image?: HTMLImageElement;
  layers: Layers;
  radius: number;
  intensity: number;
}) {
  const ref = useRef<HTMLCanvasElement>(null),
    [size, resize] = useState(600);
  useEffect(() => {
    const el = ref.current!;
    const parent = el.parentElement!;
    const update = () => {
      const side = Math.min(parent.clientWidth, parent.clientHeight);
      el.style.width = side + "px";
      el.style.height = side + "px";
      resize(Math.max(1, Math.round(side * devicePixelRatio)));
    };
    const ro = new ResizeObserver(update);
    ro.observe(parent);
    window.addEventListener("resize", update);
    return () => {
      ro.disconnect();
      window.removeEventListener("resize", update);
    };
  }, []);
  const tracks = useMemo(
    () =>
      rounds.map((r) => {
        const map = new Map<string, Track>();
        for (const p of r.positions) {
          const id = p.team + "|" + p.agent;
          if (!map.has(id))
            map.set(id, { agent: p.agent, team: p.team, points: [] });
          map.get(id)!.points.push(p);
        }
        return [...map.values()];
      }),
    [rounds],
  );
  const base = useMemo(() => {
    const el = document.createElement("canvas");
    el.width = el.height = size;
    const c = el.getContext("2d")!;
    c.scale(size / 600, size / 600);
    if (image) c.drawImage(image, 0, 0, 600, 600);
    else blueprint(c);
    if (layers.heat)
      c.drawImage(
        density(
          rounds.flatMap((r) => r.positions),
          radius,
          intensity,
        ),
        0,
        0,
        600,
        600,
      );
    if (!image)
      for (const [text, x, y] of [
        ["B SITE", 125, 257],
        ["MID", 301, 306],
        ["A SITE", 455, 220],
      ] as const) {
        c.font = '700 19px "Inter Variable", sans-serif';
        c.textAlign = "center";
        c.fillStyle = "#09101dd9";
        c.fillRect(x - 41, y - 15, 82, 30);
        c.fillStyle = "#fff";
        c.fillText(text, x, y + 7);
      }
    return el;
  }, [size, image, layers.heat, rounds, radius, intensity]);
  useEffect(() => {
    const c = ref.current!.getContext("2d")!;
    c.setTransform(size / 600, 0, 0, size / 600, 0, 0);
    c.drawImage(base, 0, 0, 600, 600);
    tracks.forEach((group, i) => {
      for (const tr of group) {
        const color = colors[tr.team];
        if (layers.trails) {
          c.strokeStyle = color;
          c.lineWidth = 2;
          c.beginPath();
          let last = -Infinity;
          for (const p of tr.points) {
            if (p.timestamp > time) break;
            if (p.timestamp < time - 10 && Number.isFinite(time)) continue;
            if (p.timestamp - last > 1.5) c.moveTo(p.x * 600, p.y * 600);
            else c.lineTo(p.x * 600, p.y * 600);
            last = p.timestamp;
          }
          c.stroke();
        }
        const p = at(
          tr,
          Number.isFinite(time) ? time : tr.points.at(-1)!.timestamp,
        );
        if (p && layers.positions) {
          c.beginPath();
          c.arc(p.x * 600, p.y * 600, 14, 0, Math.PI * 2);
          c.fillStyle = "#0a1322";
          c.fill();
          c.lineWidth = 2.5;
          c.strokeStyle = color;
          c.stroke();
          c.fillStyle = "white";
          c.textAlign = "center";
          c.font = "bold 12px sans-serif";
          c.fillText(
            tr.agent.slice(0, 2).toUpperCase(),
            p.x * 600,
            p.y * 600 + 4,
          );
        }
      }
      if (layers.kills)
        for (const k of rounds[i].kills) {
          if (!layers.heat && k.timestamp > time) continue;
          const tr = group.find(
            (t) =>
              t.team === k.victim.team &&
              t.agent.toLowerCase() === k.victim.agent?.toLowerCase(),
          );
          const v = tr && at(tr, k.timestamp);
          if (!v) continue;
          c.save();
          c.translate(v.x * 600, v.y * 600);
          c.lineCap = "round";
          c.beginPath();
          c.moveTo(-5, -5);
          c.lineTo(5, 5);
          c.moveTo(-5, 5);
          c.lineTo(5, -5);
          c.strokeStyle = "#121723";
          c.lineWidth = 7;
          c.stroke();
          c.strokeStyle = k.timestamp === time ? "#38bdf8" : "white";
          c.lineWidth = 3;
          c.stroke();
          c.restore();
        }
    });
  }, [base, tracks, time, layers, rounds, size]);
  return (
    <div className="map">
      <canvas
        ref={ref}
        width={size}
        height={size}
        aria-label="Tactical minimap"
      />
      {!rounds.some((r) => r.positions.length) && (
        <span className="empty">No position samples</span>
      )}
      {layers.heat && (
        <div className="legend">
          Low
          <div />
          High
        </div>
      )}
    </div>
  );
}
