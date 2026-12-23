"""Verify durable history and cooperative cancellation without loading CV models."""
import asyncio
import json

import pytest

from backend import job_manager
from backend.job_manager import Job, JobManager
from src.config_loader import load_config


def test_restore_checks_results_and_interruptions(tmp_path):
    db, root = tmp_path / "jobs.db", tmp_path / "jobs"
    legacy = root / ("a" * 32)
    legacy.mkdir(parents=True)
    (legacy / "match_events.json").write_text(json.dumps({"match_id": "Legacy", "map": "ascent"}))
    (legacy / "analytics_summary.json").write_text("{}")

    manager = JobManager(db, root)
    manager.restore()
    assert manager.jobs[legacy.name].status == "completed"
    manager.publish(Job(job_id="b" * 32, match_id="Active", map_name="ascent", status="processing"))

    restarted = JobManager(db, root)
    restarted.restore()
    assert len(restarted.jobs[legacy.name].result_paths) == 2
    assert restarted.jobs["b" * 32].status == "failed"

    (legacy / "analytics_summary.json").unlink()
    restarted.restore()
    assert restarted.jobs[legacy.name].status == "failed"
    restarted.delete(restarted.jobs[legacy.name])
    restarted.restore()
    assert legacy.name not in restarted.jobs and not legacy.exists()


def test_cancel_stops_worker_and_discards_late_progress(tmp_path, monkeypatch):
    def fake_pipeline(folder, config, name, map_name, enabled, seconds, window, update, flag):
        update(25, "Processing", 1, 4)
        assert flag.wait(5)
        update(99, "Late update", 4, 4)
        return {}

    monkeypatch.setattr(job_manager, "run_pipeline", fake_pipeline)

    async def exercise():
        db, root = tmp_path / "jobs.db", tmp_path / "jobs"
        manager = JobManager(db, root)
        manager.restore()
        job = Job(job_id="c" * 32, match_id="Cancel", map_name="ascent")
        manager.submit(job, load_config(), True, 1, 5)
        async def wait_for_processing():
            while manager.jobs[job.job_id].status == "queued":
                await asyncio.sleep(.01)

        await asyncio.wait_for(wait_for_processing(), 5)
        cancelled = manager.cancel(manager.jobs[job.job_id])
        with pytest.raises(ValueError, match="stop"):
            manager.delete(cancelled)
        await asyncio.gather(*manager.tasks)
        assert manager.jobs[job.job_id].status == "cancelled"
        assert manager.jobs[job.job_id].progress_pct == 25
        restarted = JobManager(db, root)
        restarted.restore()
        assert restarted.jobs[job.job_id].status == "cancelled"
        manager.delete(cancelled)
        restarted.restore()
        assert job.job_id not in restarted.jobs

    asyncio.run(exercise())
