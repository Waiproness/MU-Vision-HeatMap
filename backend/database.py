"""SQLite storage for VOD job snapshots."""
import sqlite3
from contextlib import closing, contextmanager
from collections.abc import Iterator
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY,
    match_id TEXT NOT NULL,
    map_name TEXT NOT NULL,
    status TEXT NOT NULL,
    progress_pct REAL NOT NULL,
    current_stage TEXT NOT NULL,
    created_at TEXT NOT NULL,
    completed_at TEXT,
    result_dir TEXT NOT NULL,
    error_message TEXT,
    frames_processed INTEGER NOT NULL,
    total_frames INTEGER NOT NULL
)
"""
COLUMNS = (
    "job_id", "match_id", "map_name", "status", "progress_pct", "current_stage",
    "created_at", "completed_at", "result_dir", "error_message", "frames_processed", "total_frames",
)


@contextmanager
def connect(path: Path) -> Iterator[sqlite3.Connection]:
    """Commit changes and close the connection, including on failure."""
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.row_factory = sqlite3.Row
        yield connection


def store(conn: sqlite3.Connection, job: dict) -> None:
    """Upsert a snapshot using only the declared schema columns."""
    names = ", ".join(COLUMNS)
    values = ", ".join(":" + key for key in COLUMNS)
    updates = ", ".join(f"{key}=excluded.{key}" for key in COLUMNS[1:])
    conn.execute(f"INSERT INTO jobs ({names}) VALUES ({values}) "
                 f"ON CONFLICT(job_id) DO UPDATE SET {updates}", job)
