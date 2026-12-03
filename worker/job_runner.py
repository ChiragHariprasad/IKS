"""Lightweight persisted background job worker for long-running verification and experiment jobs."""
from __future__ import annotations

import json
import sqlite3
import threading
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable


class LocalJobWorker:
    def __init__(self, root: Path, max_workers: int = 2) -> None:
        self.root = root
        self.db_path = root / "results" / "raw" / "jobs.sqlite"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="bp-worker")
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    job_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL,
                    updated_at_utc TEXT NOT NULL,
                    params_json TEXT NOT NULL,
                    result_json TEXT,
                    error_text TEXT
                )
                """
            )

    def submit(self, job_type: str, params: dict[str, Any], fn: Callable[[], Any]) -> dict[str, Any]:
        job_id = f"JOB-{uuid.uuid4().hex[:10].upper()}"
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO jobs (job_id, job_type, status, created_at_utc, updated_at_utc, params_json)
                VALUES (?, ?, 'queued', ?, ?, ?)
                """,
                (job_id, job_type, now, now, json.dumps(params, default=str)),
            )

        def _runner() -> None:
            t_start = datetime.now(timezone.utc).isoformat()
            with self._lock, self._connect() as conn:
                conn.execute(
                    "UPDATE jobs SET status='running', updated_at_utc=? WHERE job_id=?",
                    (t_start, job_id),
                )
            try:
                res = fn()
                t_end = datetime.now(timezone.utc).isoformat()
                with self._lock, self._connect() as conn:
                    conn.execute(
                        "UPDATE jobs SET status='completed', updated_at_utc=?, result_json=? WHERE job_id=?",
                        (t_end, json.dumps(res, default=str), job_id),
                    )
            except Exception:
                t_end = datetime.now(timezone.utc).isoformat()
                err = traceback.format_exc()
                with self._lock, self._connect() as conn:
                    conn.execute(
                        "UPDATE jobs SET status='failed', updated_at_utc=?, error_text=? WHERE job_id=?",
                        (t_end, err, job_id),
                    )

        self._executor.submit(_runner)
        return self.get_job(job_id)  # type: ignore[return-value]

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
        if not row:
            return None
        return {
            "job_id": row["job_id"],
            "job_type": row["job_type"],
            "status": row["status"],
            "created_at_utc": row["created_at_utc"],
            "updated_at_utc": row["updated_at_utc"],
            "params": json.loads(row["params_json"]),
            "result": json.loads(row["result_json"]) if row["result_json"] else None,
            "error_text": row["error_text"],
        }

    def list_jobs(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM jobs ORDER BY created_at_utc DESC LIMIT ?", (limit,)).fetchall()
        return [
            {
                "job_id": r["job_id"],
                "job_type": r["job_type"],
                "status": r["status"],
                "created_at_utc": r["created_at_utc"],
                "updated_at_utc": r["updated_at_utc"],
                "params": json.loads(r["params_json"]),
                "result": json.loads(r["result_json"]) if r["result_json"] else None,
                "error_text": r["error_text"],
            }
            for r in rows
        ]
