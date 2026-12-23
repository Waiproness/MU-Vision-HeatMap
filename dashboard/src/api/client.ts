import { z } from "zod";
import { eventsSchema, summarySchema } from "../types";
import { game } from "../data/game";

const base = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(
  /\/$/,
  "",
);
const offline =
  "Cannot reach the analysis server. Start FastAPI and try again.";
const jobSchema = z.object({
  job_id: z.string(),
  match_id: z.string(),
  map_name: z.string(),
  status: z.enum(["queued", "processing", "analyzing", "completed", "failed", "cancelled"]),
  progress_pct: z.number(),
  current_stage: z.string(),
  frames_processed: z.number(),
  total_frames: z.number(),
  error_message: z.string().nullable(),
});
export type Job = z.infer<typeof jobSchema>;
export function message(error: unknown) {
  if (error instanceof z.ZodError || error instanceof SyntaxError)
    return "Unexpected response from the analysis server.";
  return error instanceof Error
    ? error.message
    : "Could not complete this request.";
}
function detail(body: unknown) {
  if (
    body &&
    typeof body === "object" &&
    "detail" in body &&
    typeof body.detail === "string"
  )
    return body.detail;
  return "Request failed. Check the video and analysis settings.";
}
async function request(path: string, method = "GET"): Promise<unknown> {
  const res = await fetch(base + "/api/" + path, {
    method,
    cache: "no-store",
    signal: AbortSignal.timeout(30000),
  }).catch(() => {
    throw Error(offline);
  });
  if (res.status === 204) return;
  const body: unknown = await res.json();
  if (!res.ok) throw Error(detail(body));
  return body;
}
const get = request;
export function cancelJob(id: string) {
  return request("jobs/" + encodeURIComponent(id) + "/cancel", "POST");
}
export function deleteJob(id: string) {
  return request("jobs/" + encodeURIComponent(id), "DELETE");
}
export function isTerminal(status: Job["status"]) {
  return status === "completed" || status === "failed" || status === "cancelled";
}
export async function fetchAvailableMaps() {
  return z.array(z.string()).parse(await get("maps"));
}
export async function fetchJobHistory() {
  return jobSchema.array().parse(await get("jobs"));
}
export function uploadVod(
  form: FormData,
  onUpload: (percent: number) => void,
): Promise<string> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", base + "/api/jobs/upload");
    xhr.responseType = "json";
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onUpload(Math.round((100 * e.loaded) / e.total));
    };
    xhr.onerror = () => reject(Error(offline));
    xhr.onload = () => {
      const parsed = z.object({ job_id: z.string() }).safeParse(xhr.response);
      if (xhr.status === 202 && parsed.success) resolve(parsed.data.job_id);
      else reject(Error(detail(xhr.response)));
    };
    xhr.send(form);
  });
}
export function subscribeJobProgress(
  id: string,
  onUpdate: (j: Job) => void,
  onError: (msg: string) => void,
) {
  const url = "jobs/" + encodeURIComponent(id);
  const source = new EventSource(base + "/api/" + url + "/events");
  let stopped = false,
    timer: number | undefined;
  function stop() {
    stopped = true;
    source.close();
    window.clearTimeout(timer);
  }
  function receive(job: Job) {
    if (stopped) return;
    if (isTerminal(job.status)) stop();
    onUpdate(job);
  }
  async function poll() {
    if (stopped) return;
    try {
      receive(jobSchema.parse(await get(url + "/status")));
      if (!stopped) timer = window.setTimeout(poll, 1200);
    } catch (e) {
      if (!stopped) {
        stop();
        onError(message(e));
      }
    }
  }
  source.onmessage = (e) => {
    try {
      receive(jobSchema.parse(JSON.parse(e.data)));
    } catch {
      source.close();
      void poll();
    }
  };
  source.onerror = () => {
    source.close();
    void poll();
  };
  return stop;
}
export async function fetchJobResult(id: string) {
  const result = z
    .object({
      match_events: eventsSchema,
      analytics_summary: summarySchema,
      minimap_url: z.string(),
    })
    .parse(await get("jobs/" + encodeURIComponent(id) + "/result"));
  const image = new Image();
  image.crossOrigin = "anonymous";
  image.src = new URL(result.minimap_url, base).href;
  await image.decode().catch(() => {
    throw Error("Could not load the minimap. Check the map file and retry.");
  });
  return { data: game(result.match_events, result.analytics_summary), image };
}
