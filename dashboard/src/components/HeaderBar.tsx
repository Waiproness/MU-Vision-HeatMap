import { useEffect, useState } from "react";
import { FileVideo, Trash2 } from "lucide-react";
import {
  fetchJobHistory,
  fetchJobResult,
  deleteJob,
  isTerminal,
  message,
  type Job,
} from "../api/client";
import { VodUploadModal } from "./VodUploadModal";
import { Upload, ImagePlus, MapPin, RotateCcw } from "lucide-react";
import {
  eventsSchema,
  summarySchema,
  type Events,
  type Summary,
  type Game,
} from "../types";
import { game } from "../data/game";

export function HeaderBar({
  data,
  demo,
  onLoad,
  onMap,
  reset,
  onAnalyze,
}: {
  data: Game;
  demo: boolean;
  onLoad: (g: Game) => void;
  onMap: (image?: HTMLImageElement) => void;
  reset: () => void;
  onAnalyze: () => void;
}) {
  const [files, setFiles] = useState<{ events?: Events; summary?: Summary }>(
    {},
  );
  const [error, setError] = useState("");
  const [show, setShow] = useState(false);
  const [history, setHistory] = useState<Job[]>([]);
  const [opening, setOpening] = useState(false);
  const [source, setSource] = useState("");
  const [selected, setSelected] = useState("");
  const [revision, setRevision] = useState(0);
  const selectedJob = history.find((job) => job.job_id === selected);
  useEffect(() => {
    let active = true;
    let timer: number | undefined;
    async function refresh() {
      try {
        const jobs = await fetchJobHistory();
        if (!active) return;
        setHistory(jobs);
        if (jobs.some((j) => !isTerminal(j.status)))
          timer = window.setTimeout(refresh, 2000);
      } catch {
        if (active) setHistory([]);
      }
    }
    void refresh();
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [show, revision]);
  async function openJob(id: string) {
    setOpening(true);
    try {
      const result = await fetchJobResult(id);
      onLoad(result.data);
      onMap(result.image);
      setSource(id);
      setSelected(id);
      setFiles({});
      setShow(false);
      setError("");
    } finally {
      setOpening(false);
    }
  }
  async function removeMatch(job: Job) {
    if (!window.confirm(`Delete "${job.match_id}" and its saved video and results?`)) return;
    setOpening(true);
    try {
      await deleteJob(job.job_id);
      setHistory((jobs) => jobs.filter((item) => item.job_id !== job.job_id));
      setSelected("");
      setRevision((count) => count + 1);
      if (source === job.job_id) {
        setSource("");
        reset();
      }
      setError("");
    } catch (e) {
      setError(message(e));
    } finally {
      setOpening(false);
    }
  }
  async function load(list: File[]) {
    try {
      let events: Events | undefined, summary: Summary | undefined;
      for (const f of list) {
        const json: unknown = JSON.parse(await f.text());
        const e = eventsSchema.safeParse(json),
          s = summarySchema.safeParse(json);
        if (e.success && !events) events = e.data;
        else if (s.success && !summary) summary = s.data;
        else
          throw Error(
            "Select one valid match events file and/or one analytics summary.",
          );
      }
      if (!events && !summary) return;
      const compatible = (e: Events, s: Summary) =>
        e.match_id === s.match_meta.match_id &&
        e.map === s.match_meta.map &&
        e.rounds.length === s.rounds.length &&
        e.rounds.every((r) =>
          s.rounds.some(
            (v) =>
              v.round_number === r.round_number &&
              v.kills_enriched.length === r.kills.length,
          ),
        );
      if (events && summary && !compatible(events, summary))
        throw Error("The files describe different matches or rounds.");
      if (
        !summary &&
        events &&
        files.summary &&
        compatible(events, files.summary)
      )
        summary = files.summary;
      if (
        !events &&
        summary &&
        files.events &&
        compatible(files.events, summary)
      )
        events = files.events;
      const next = game(events, summary);
      if (
        new Set(next.rounds.map((r) => r.round_number)).size !==
        next.rounds.length
      )
        throw Error("Duplicate round number.");
      if (next.map !== data.map) onMap();
      onLoad(next);
      setSource("");
      setFiles({ events, summary });
      setError("");
    } catch (e) {
      setError(
        e instanceof SyntaxError
          ? "Invalid JSON. Check the file and try again."
          : e instanceof Error
            ? e.message
            : "Cannot read files.",
      );
    }
  }
  async function image(f: File) {
    const url = URL.createObjectURL(f);
    try {
      const img = new Image();
      img.src = url;
      await img.decode();
      if (!["image/png", "image/jpeg"].includes(f.type)) throw Error();
      onMap(img);
      setError("");
    } catch {
      setError("Choose a valid PNG or JPEG minimap.");
    } finally {
      URL.revokeObjectURL(url);
    }
  }
  return (
    <>
      <header className="flex items-center gap-5 flex-wrap">
        <div className="brand flex items-center gap-2">
          <span className="brand-mark text-highlight">MU</span>
          <span className="brand-name text-foreground">Vision HeatMap</span>
        </div>
        <div className="identity flex items-center gap-3">
          <strong>{data.id}</strong>
          <span className="flex gap-1 items-center">
            <MapPin />
            {data.map}
          </span>
          <small>
            {demo
              ? "Demo"
              : source
                ? "VOD"
                : files.events && files.summary
                  ? "Both files"
                  : files.events
                    ? "Events"
                    : "Summary"}
          </small>
        </div>
        <div className="actions flex gap-2 ml-auto items-center flex-wrap">
          <select
            aria-label="Recent Matches"
            value={selectedJob?.job_id ?? ""}
            disabled={opening}
            onFocus={() =>
              void fetchJobHistory()
                .then(setHistory)
                .catch((e) => setError(message(e)))
            }
            onChange={(e) => {
              const job = history.find((item) => item.job_id === e.target.value);
              setSelected(e.target.value);
              if (job?.status === "completed")
                void openJob(job.job_id).catch((err) =>
                  setError(message(err)),
                );
            }}
          >
            <option value="" disabled>
              {opening ? "Loading…" : "Recent Matches"}
            </option>
            {!history.length && <option disabled>No recent matches</option>}
            {history.map((j) => (
              <option
                key={j.job_id}
                value={j.job_id}
              >
                {j.match_id} · {j.map_name} ·{" "}
                {j.status === "completed" ? j.job_id.slice(0, 6) : j.status}
              </option>
            ))}
          </select>
          {selectedJob && isTerminal(selectedJob.status) && (
            <button type="button" className="btn" title="Delete Match" aria-label="Delete Match"
              disabled={opening} onClick={() => void removeMatch(selectedJob)}>
              <Trash2 />
            </button>
          )}
          <button
            title="Reset to demo"
            aria-label="Reset to demo"
            onClick={() => {
              setFiles({});
              setSource("");
              reset();
              setError("");
            }}
          >
            <RotateCcw />
          </button>
          <label className="btn">
            <ImagePlus />
            Map image
            <input
              className="sr-only"
              type="file"
              accept=".png,.jpg,.jpeg"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) void image(f);
                e.target.value = "";
              }}
            />
          </label>
          <label className="btn">
            <Upload />
            Import JSON
            <input
              type="file"
              className="sr-only"
              multiple
              accept=".json"
              onChange={(e) => {
                void load(Array.from(e.target.files ?? []));
                e.target.value = "";
              }}
            />
          </label>
          <button
            className="btn primary"
            disabled={opening}
            onClick={() => {
              onAnalyze();
              setError("");
              setShow(true);
            }}
          >
            <FileVideo />
            Analyze VOD (.mp4)
          </button>
        </div>
      </header>
      {show && (
        <VodUploadModal
          currentMap={data.map}
          onClose={() => setShow(false)}
          onComplete={openJob}
        />
      )}
      {error && (
        <p
          role="alert"
          className="text-center p-3"
          onClick={() => setError("")}
        >
          {error}
        </p>
      )}
    </>
  );
}
