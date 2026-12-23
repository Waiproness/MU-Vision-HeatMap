import { useEffect, useRef, useState, type FormEvent } from "react";
import { CloudUpload, FileVideo, ScanLine, X, AlertCircle } from "lucide-react";
import {
  fetchAvailableMaps,
  cancelJob,
  isTerminal,
  uploadVod,
  subscribeJobProgress,
  message,
  type Job,
} from "../api/client";

export function VodUploadModal({
  onClose,
  onComplete,
  currentMap,
}: {
  onClose: () => void;
  onComplete: (id: string) => Promise<void>;
  currentMap: string;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [maps, setMaps] = useState<string[]>([]),
    [file, setFile] = useState<File>(),
    [drag, setDrag] = useState(false);
  const [upload, setUpload] = useState<number>(),
    [id, setId] = useState(""),
    [job, setJob] = useState<Job>();
  const [error, setError] = useState(""),
    [attempt, retry] = useState(0);
  const [cancelling, setCancelling] = useState(false);
  const busy = upload !== undefined || !!id;
  const complete = useRef(onComplete);
  useEffect(() => {
    complete.current = onComplete;
  }, [onComplete]);
  useEffect(() => {
    const el = dialog.current!;
    el.showModal();
    return () => el.close();
  }, []);
  useEffect(() => {
    let active = true;
    fetchAvailableMaps()
      .then((list) => {
        if (active) {
          setMaps(list);
          if (!list.length)
            setError("No maps available. Run tools/fetch_valorant_assets.py.");
        }
      })
      .catch((e) => {
        if (active) setError(message(e));
      });
    return () => {
      active = false;
    };
  }, [attempt]);
  useEffect(() => {
    if (!id) return;
    function fail(msg: string) {
      setError(msg);
      setId("");
    }
    return subscribeJobProgress(
      id,
      (j) => {
        setJob(j);
        if (j.status === "failed") fail(j.error_message || "Analysis failed.");
        if (j.status === "cancelled") {
          setId("");
          setError("");
        }
        if (j.status === "completed")
          void complete.current(id).catch((e) => fail(message(e)));
      },
      fail,
    );
  }, [id]);
  async function cancelAnalysis() {
    setCancelling(true);
    setError("");
    try {
      await cancelJob(id);
    } catch (e) {
      setError(message(e));
    } finally {
      setCancelling(false);
    }
  }
  function choose(f?: File) {
    if (!f) return;
    setFile(undefined);
    if (!/\.mp4$/i.test(f.name) || !f.size) {
      setError("Choose a non-empty .mp4 file.");
      return;
    }
    setFile(f);
    if (maps.length) setError("");
  }
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!file || busy) return;
    const form = new FormData(e.currentTarget);
    form.set("video", file);
    form.set("enable_minimap", String(form.has("enable_minimap")));
    for (const k of ["max_seconds", "match_id"])
      if (!String(form.get(k)).trim()) form.delete(k);
    setError("");
    setJob(undefined);
    setUpload(0);
    try {
      setId(await uploadVod(form, setUpload));
    } catch (err) {
      setError(message(err));
    } finally {
      setUpload(undefined);
    }
  }
  const percent = upload ?? job?.progress_pct ?? 0;
  return (
    <dialog
      ref={dialog}
      className="vod"
      aria-labelledby="vod-title"
      onCancel={(e) => {
        e.preventDefault();
        if (upload === undefined) onClose();
      }}
    >
      <h2 id="vod-title">
        <ScanLine />
        Analyze VOD
        <button
          className="ml-auto"
          disabled={upload !== undefined}
          aria-label="Close"
          onClick={onClose}
        >
          <X />
        </button>
      </h2>
      <form onSubmit={submit}>
        <fieldset disabled={busy} hidden={busy}>
          <label
            className={"drop " + (drag ? "dragging" : "")}
            onDragOver={(e) => {
              e.preventDefault();
              setDrag(true);
            }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDrag(false);
              choose(e.dataTransfer.files[0]);
            }}
          >
            {file ? <FileVideo /> : <CloudUpload />}
            <strong>{file ? file.name : "Drop your MP4 here"}</strong>
            <span>
              {file
                ? (file.size / 1048576).toFixed(1) + " MB · Click to replace"
                : "1920 × 1080 · Click to browse"}
            </span>
            <input
              className="sr-only"
              type="file"
              accept=".mp4,video/mp4"
              onChange={(e) => {
                choose(e.target.files?.[0]);
                e.target.value = "";
              }}
            />
          </label>
          <div className="vod-fields">
            <label>
              Map
              <select
                name="map_name"
                required
                key={maps.join()}
                defaultValue={
                  maps.includes(currentMap.toLowerCase())
                    ? currentMap.toLowerCase()
                    : ""
                }
              >
                <option disabled value="">
                  {maps.length ? "Select map" : "Loading maps…"}
                </option>
                {maps.map((m) => (
                  <option key={m} value={m}>
                    {m[0].toUpperCase() + m.slice(1)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Match ID
              <input
                name="match_id"
                maxLength={128}
                placeholder="Use filename"
              />
            </label>
            <label>
              Max seconds
              <input
                name="max_seconds"
                type="number"
                step="any"
                min=".001"
                placeholder="Full match"
              />
            </label>
            <label>
              Trade window (s)
              <input
                type="number"
                name="trade_window"
                step="any"
                min="0"
                defaultValue="5"
                required
              />
            </label>
          </div>
          <label className="flex gap-2 items-center">
            <input
              type="checkbox"
              role="switch"
              name="enable_minimap"
              defaultChecked
            />
            Minimap YOLO
          </label>
        </fieldset>
        {busy && (
          <div aria-live="polite" className="progress-block">
            <strong>{file?.name}</strong>
            <div className="flex justify-between gap-3">
              <span>
                {upload !== undefined
                  ? "Uploading video"
                  : job?.status === "completed"
                    ? "Opening results"
                    : (job?.current_stage ?? "Queued")}
              </span>
              <b>{percent.toFixed(1)}%</b>
            </div>
            <progress max={100} value={percent} aria-label="Progress" />
            {job && (
              <span>
                {job.frames_processed.toLocaleString()} /{" "}
                {job.total_frames.toLocaleString()} sampled frames
              </span>
            )}
          </div>
        )}
        {error && (
          <div role="alert" className="flex items-center gap-2">
            <AlertCircle />
            {error}
          </div>
        )}
        {!busy && job?.status === "cancelled" && (
          <p role="status" className="muted">Analysis cancelled.</p>
        )}
        {busy ? (
          id && (
            <div className="flex gap-2 flex-wrap">
              <button type="button" className="btn" onClick={onClose}>
                Run in background
              </button>
              {(!job || !isTerminal(job.status)) && (
                <button type="button" className="btn" disabled={cancelling}
                  onClick={() => void cancelAnalysis()}>
                  {cancelling ? "Cancelling…" : "Cancel Analysis"}
                </button>
              )}
            </div>
          )
        ) : error && !maps.length ? (
          <button
            className="btn"
            type="button"
            onClick={() => {
              setError("");
              retry((n) => n + 1);
            }}
          >
            Retry connection
          </button>
        ) : (
          <button
            type="submit"
            disabled={!file || !maps.length}
            className="btn primary"
          >
            <ScanLine />
            {error ? "Retry analysis" : "Start analysis"}
          </button>
        )}
      </form>
    </dialog>
  );
}
