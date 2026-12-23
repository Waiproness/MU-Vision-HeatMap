"""Persistent job registry with one worker for the shared GPU."""
import asyncio
import json
import logging
import re
import shutil
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from pathlib import Path
from threading import Event
from typing import Literal

from pydantic import BaseModel, Field

from src.config_loader import Config
from .database import SCHEMA, connect, store
from .pipeline_runner import JOBS, ROOT, run_pipeline

Status = Literal["queued", "processing", "analyzing", "completed", "failed", "cancelled"]
TERMINAL = ("completed", "failed", "cancelled")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Job(BaseModel):
    """Serializable snapshot of a single VOD analysis."""

    job_id: str
    match_id: str
    map_name: str
    status: Status = "queued"
    progress_pct: float = 0
    current_stage: str = "Queued"
    frames_processed: int = 0
    total_frames: int = 0
    error_message: str | None = None
    result_paths: dict[str, str] = Field(default_factory=dict)
    created_at: str = Field(default_factory=now)
    completed_at: str | None = None
    result_dir: str = ""


class JobManager:
    """Keep state changes and SSE notifications on the event loop."""

    def __init__(self, db: Path = ROOT / "output/jobs.db", root: Path = JOBS) -> None:
        self.db, self.root = db, root
        self.jobs: dict[str, Job] = {}
        self.listeners: dict[str, set[asyncio.Queue[Job]]] = {}
        self.worker = asyncio.Semaphore(1)
        self.tasks: set[asyncio.Task[None]] = set()
        self.cancels: dict[str, Event] = {}
        self.running: set[str] = set()

    def restore(self) -> None:
        """Recover finished matches and mark interrupted or incomplete jobs failed."""
        self.db.parent.mkdir(parents=True, exist_ok=True)
        with connect(self.db) as conn:
            conn.execute(SCHEMA)
            conn.execute("BEGIN IMMEDIATE")
            if conn.execute("PRAGMA user_version").fetchone()[0] == 0:
                for folder in self.root.glob("*"):
                    if not re.fullmatch(r"[0-9a-f]{32}", folder.name):
                        continue
                    paths = self.result_paths(folder.name)
                    if not paths:
                        continue
                    try:
                        info = json.loads(Path(paths["match_events"]).read_bytes())
                        date = datetime.fromtimestamp(folder.stat().st_mtime, timezone.utc).isoformat()
                        job = Job(job_id=folder.name, match_id=info["match_id"], map_name=info["map"],
                                  status="completed", progress_pct=100, current_stage="Completed",
                                  created_at=date, completed_at=date, result_dir=str(folder))
                    except (OSError, ValueError, KeyError, TypeError):
                        continue
                    store(conn, job.model_dump())
                conn.execute("PRAGMA user_version = 1")
            self.jobs.clear()
            for row in conn.execute("SELECT * FROM jobs ORDER BY created_at, job_id").fetchall():
                job = Job.model_validate(dict(row))
                if job.status == "completed":
                    job.result_paths = self.result_paths(job.job_id)
                    if not job.result_paths:
                        job.error_message = "Saved result files are missing."
                elif job.status not in TERMINAL:
                    job.error_message = "Analysis was interrupted by a server restart."
                if job.error_message and job.status not in ("failed", "cancelled"):
                    job.status, job.current_stage = "failed", "Failed"
                    job.completed_at = now()
                    store(conn, job.model_dump())
                self.jobs[job.job_id] = job

    def result_paths(self, job_id: str) -> dict[str, str]:
        folder = self.root / job_id
        paths = {name: folder / f"{name}.json" for name in ("match_events", "analytics_summary")}
        return {name: str(path) for name, path in paths.items()} if all(
            path.is_file() for path in paths.values()) else {}

    def submit(self, job: Job, config: Config, enable: bool, seconds: float | None,
               window: float) -> None:
        """Queue an independent task that survives browser disconnection."""
        job.result_dir = str(self.root / job.job_id)
        self.publish(job)
        flag = self.cancels[job.job_id] = Event()
        task = asyncio.create_task(self._run(job, config, enable, seconds, window, flag))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    def publish(self, job: Job) -> None:
        """Replace the snapshot and notify connected clients."""
        previous = self.jobs.get(job.job_id)
        if job.status in TERMINAL:
            job.completed_at = now()
        if (previous is None or previous.status != job.status
                or int(previous.progress_pct) != int(job.progress_pct)):
            with connect(self.db) as conn:
                store(conn, job.model_dump())
        self.jobs[job.job_id] = job
        for queue in self.listeners.get(job.job_id, set()):
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(job)

    def cancel(self, job: Job) -> Job:
        """Publish cancellation immediately and let the worker unwind cooperatively."""
        if job.status == "cancelled":
            return job
        if job.status in TERMINAL:
            raise ValueError("This job has already finished.")
        self.cancels[job.job_id].set()
        updated = job.model_copy(update=dict(status="cancelled", current_stage="Cancelled"))
        self.publish(updated)
        if job.job_id not in self.running:
            self.cancels.pop(job.job_id, None)
        return updated

    def delete(self, job: Job) -> None:
        """Remove a terminal job after the worker has released its files."""
        if job.status not in TERMINAL or job.job_id in self.cancels:
            raise ValueError("Wait for the job to stop before deleting it.")
        folder = self.root / job.job_id
        if (not re.fullmatch(r"[0-9a-f]{32}", job.job_id)
                or folder.resolve() != self.root.resolve() / job.job_id):
            raise ValueError("Invalid job directory.")
        if folder.exists():
            shutil.rmtree(folder)
        with connect(self.db) as conn:
            conn.execute("DELETE FROM jobs WHERE job_id = ?", (job.job_id,))
        del self.jobs[job.job_id]

    async def _run(self, job: Job, config: Config, enable: bool, seconds: float | None,
                   window: float, flag: Event) -> None:
        """Run CPU/GPU work outside the async server."""
        loop = asyncio.get_running_loop()

        def update(pct: float, stage: str, done: int, total: int) -> None:
            snapshot = job.model_copy(update=dict(
                status="analyzing" if pct > 95 else "processing",
                progress_pct=round(pct, 2), current_stage=stage,
                frames_processed=done, total_frames=total))
            def publish_progress() -> None:
                if not flag.is_set():
                    self.publish(snapshot)

            loop.call_soon_threadsafe(publish_progress)

        try:
            async with self.worker:
                if flag.is_set():
                    return
                self.running.add(job.job_id)
                paths = await asyncio.to_thread(
                    run_pipeline, self.root / job.job_id, config, job.match_id, job.map_name,
                    enable, seconds, window, update, flag)
                if not flag.is_set():
                    self.publish(self.jobs[job.job_id].model_copy(update=dict(
                        status="completed", progress_pct=100, current_stage="Completed", result_paths=paths)))
        except Exception as exc:
            if not flag.is_set():
                logging.exception("Analysis failed for %s", job.job_id)
                message = str(exc) if isinstance(exc, ValueError) else "Analysis failed. Check the backend log."
                self.publish(self.jobs[job.job_id].model_copy(update=dict(
                    status="failed", current_stage="Failed", error_message=message)))
        finally:
            self.running.discard(job.job_id)
            self.cancels.pop(job.job_id, None)

    async def stream(self, job: Job) -> AsyncIterator[str]:
        """Send the current status on reconnect, with heartbeats while idle."""
        job_id = job.job_id
        queue: asyncio.Queue[Job] = asyncio.Queue(maxsize=32)
        listeners = self.listeners.setdefault(job_id, set())
        listeners.add(queue)
        queue.put_nowait(self.jobs.get(job_id, job))
        try:
            while True:
                try:
                    snapshot = await asyncio.wait_for(queue.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
                    continue
                yield f"data: {snapshot.model_dump_json()}\n\n"
                if snapshot.status in TERMINAL:
                    return
        finally:
            listeners.discard(queue)
            if not listeners:
                self.listeners.pop(job_id, None)
