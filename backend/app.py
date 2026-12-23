"""Local FastAPI entry point for MU Vision HeatMap."""
import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles

from src.config_loader import load_config
from .job_manager import Job, JobManager
from .pipeline_runner import JOBS, MAPS, save_upload

manager = JobManager()


@asynccontextmanager
async def lifespan(_: FastAPI):
    manager.restore()
    try:
        yield
    finally:
        for flag in manager.cancels.values():
            flag.set()
        await asyncio.gather(*manager.tasks)


app = FastAPI(title="MU Vision HeatMap", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type"])
app.mount("/api/minimaps", StaticFiles(directory=MAPS), name="minimaps")


@app.get("/api/maps")
def maps() -> list[str]:
    """List map names backed by PNG files."""
    return sorted(p.stem for p in MAPS.glob("*.png") if p.is_file())


@app.post("/api/jobs/upload", status_code=202)
async def upload(video: UploadFile, map_name: str = Form(...),
                 match_id: str | None = Form(None, max_length=128),
                 enable_minimap: bool = Form(True),
                 max_seconds: float | None = Form(None, gt=0, allow_inf_nan=False),
                 trade_window: float = Form(5.0, ge=0, allow_inf_nan=False)) -> dict[str, str]:
    """Store a validated upload before handing it off to the worker."""
    filename = Path(video.filename or "")
    if filename.suffix.lower() != ".mp4":
        raise HTTPException(400, "Choose an MP4 file.")
    name = map_name.strip().lower()
    if name not in maps():
        raise HTTPException(400, "Choose an available map.")
    job = Job(job_id=uuid4().hex, map_name=name, match_id=(match_id or "").strip() or filename.stem)
    try:
        config = load_config()
        await asyncio.to_thread(save_upload, video.file, JOBS / job.job_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except OSError as exc:
        raise HTTPException(500, "Could not store the video. Check disk space.") from exc
    finally:
        await video.close()
    manager.submit(job, config, enable_minimap, max_seconds, trade_window)
    return {"job_id": job.job_id, "status": job.status}


@app.get("/api/jobs")
async def history() -> list[Job]:
    """List persisted jobs, newest first."""
    return list(reversed(manager.jobs.values()))


@app.get("/api/jobs/{job_id}/status")
async def status(job_id: str) -> Job:
    """Read the current snapshot for polling clients."""
    if job_id not in manager.jobs:
        raise HTTPException(404, "Job not found.")
    return manager.jobs[job_id]


@app.get("/api/jobs/{job_id}/events")
async def events(job_id: str) -> StreamingResponse:
    """Subscribe to progress until the job reaches a terminal state."""
    job = await status(job_id)
    return StreamingResponse(manager.stream(job), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/jobs/{job_id}/cancel")
async def cancel(job_id: str) -> Job:
    job = await status(job_id)
    try:
        return manager.cancel(job)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.delete("/api/jobs/{job_id}", status_code=204)
async def delete(job_id: str) -> None:
    job = await status(job_id)
    try:
        manager.delete(job)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    except OSError as exc:
        raise HTTPException(500, "Could not remove the job files.") from exc


@app.get("/api/jobs/{job_id}/result")
async def result(job_id: str) -> dict[str, object]:
    """Return both completed documents and the corresponding map URL."""
    job = await status(job_id)
    if job.status != "completed":
        raise HTTPException(409, job.error_message or f"No result for job in state {job.status}.")

    def read_results() -> dict[str, object]:
        return {key: json.loads((manager.root / job_id / f"{key}.json").read_bytes())
                for key in job.result_paths}

    try:
        payload = await asyncio.to_thread(read_results)
    except (OSError, ValueError) as exc:
        raise HTTPException(500, "Saved results are missing or unreadable.") from exc
    return {**payload, "minimap_url": f"/api/minimaps/{job.map_name}.png"}
