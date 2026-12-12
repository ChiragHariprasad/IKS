"""Immutable SQLite + Parquet + filesystem run archive and provenance store."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd

from beyond_panchanga.provenance.models import (
    ArtifactRecord,
    RunManifest,
    collect_dataset_checksums,
    collect_environment_metadata,
    sha256_file,
    sha256_json,
)


class RunArchiveStore:
    """Append-only run manifest and artifact archive backed by SQLite, Parquet, and hash-chained JSONL."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.raw_dir = root / "results" / "raw"
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.raw_dir / "runs.sqlite"
        self.ledger_path = self.raw_dir / "archive_ledger.jsonl"
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    created_at_utc TEXT NOT NULL,
                    experiment_id TEXT,
                    is_exploratory INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    manifest_sha256 TEXT NOT NULL,
                    manifest_json TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS discrepancies (
                    case_id TEXT PRIMARY KEY,
                    run_a TEXT NOT NULL,
                    run_b TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                )
                """
            )

    def save_run(
        self,
        manifest: RunManifest,
        events_df: pd.DataFrame | None = None,
        extra_json: dict[str, Any] | None = None,
    ) -> RunManifest:
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if conn.execute("SELECT 1 FROM runs WHERE run_id = ?", (manifest.run_id,)).fetchone():
                raise ValueError(f"Immutable run violation: run_id '{manifest.run_id}' already exists.")
            self._write_run_artifacts(manifest, events_df, extra_json)
            conn.execute(
                """
                INSERT INTO runs (run_id, created_at_utc, experiment_id, is_exploratory, status, manifest_sha256, manifest_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    manifest.run_id,
                    manifest.created_at_utc,
                    manifest.experiment_id,
                    1 if manifest.is_exploratory else 0,
                    manifest.status,
                    manifest.manifest_sha256,
                    manifest.model_dump_json(),
                ),
            )
        return manifest

    def _write_run_artifacts(
        self,
        manifest: RunManifest,
        events_df: pd.DataFrame | None,
        extra_json: dict[str, Any] | None,
    ) -> None:
        run_dir = self.raw_dir / manifest.run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        artifacts: list[ArtifactRecord] = list(manifest.output_artifacts)

        if events_df is not None and not events_df.empty:
            pq_path = run_dir / "events.parquet"
            events_df.to_parquet(pq_path, index=False)
            artifacts.append(
                ArtifactRecord(
                    path=str(pq_path.relative_to(self.root)).replace("\\", "/"),
                    format="parquet",
                    sha256=sha256_file(pq_path),
                    size_bytes=pq_path.stat().st_size,
                    role="event_results",
                )
            )
        if extra_json is not None:
            ex_path = run_dir / "summary.json"
            ex_path.write_text(json.dumps(extra_json, indent=2, default=str), encoding="utf-8")
            artifacts.append(
                ArtifactRecord(
                    path=str(ex_path.relative_to(self.root)).replace("\\", "/"),
                    format="json",
                    sha256=sha256_file(ex_path),
                    size_bytes=ex_path.stat().st_size,
                    role="run_summary",
                )
            )

        if not manifest.environment_metadata:
            manifest.environment_metadata = collect_environment_metadata(self.root)
        if not manifest.dataset_checksums:
            manifest.dataset_checksums = collect_dataset_checksums(self.root)
            manifest.dataset_version_hash = sha256_json(manifest.dataset_checksums)

        canonical_payload = {
            "events": events_df.to_dict(orient="records") if events_df is not None and not events_df.empty else [],
            "summary": extra_json or {},
        }
        manifest.canonical_output_sha256 = sha256_json(canonical_payload)
        manifest.content_addressed_id = sha256_json({
            "profiles": manifest.profile_ids_and_hashes,
            "engines": manifest.engine_ids_and_versions,
            "inputs": manifest.inputs_summary,
            "canonical_output": manifest.canonical_output_sha256,
        })[:24]

        manifest.output_artifacts = artifacts
        manifest.manifest_sha256 = manifest.compute_manifest_hash()

        prev_hash = "0" * 64
        if self.ledger_path.exists():
            lines = [ln.strip() for ln in self.ledger_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
            if lines:
                prev_hash = json.loads(lines[-1])["entry_sha256"]
        chain_payload = {
            "prev_entry_sha256": prev_hash,
            "run_id": manifest.run_id,
            "manifest_sha256": manifest.manifest_sha256,
            "canonical_output_sha256": manifest.canonical_output_sha256,
            "content_addressed_id": manifest.content_addressed_id,
        }
        manifest.ledger_chain_hash = sha256_json(chain_payload)
        ledger_entry = {**chain_payload, "entry_sha256": manifest.ledger_chain_hash, "created_at_utc": manifest.created_at_utc}
        with self.ledger_path.open("a", encoding="utf-8") as lf:
            lf.write(json.dumps(ledger_entry, sort_keys=True) + "\n")

        manifest_path = run_dir / "manifest.json"
        manifest_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")


    def list_runs(self, limit: int = 100) -> list[RunManifest]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT manifest_json FROM runs ORDER BY created_at_utc DESC LIMIT ?", (limit,)
            ).fetchall()
        return [RunManifest.model_validate_json(r["manifest_json"]) for r in rows]

    def get_run(self, run_id: str) -> RunManifest | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT manifest_json FROM runs WHERE run_id = ?", (run_id,)
            ).fetchone()
        return RunManifest.model_validate_json(row["manifest_json"]) if row else None

    def get_run_events(self, run_id: str) -> list[dict[str, Any]]:
        pq_path = self.raw_dir / run_id / "events.parquet"
        if not pq_path.exists():
            return []
        df = pd.read_parquet(pq_path)
        return df.to_dict(orient="records")

    def get_run_summary(self, run_id: str) -> dict[str, Any] | None:
        ex_path = self.raw_dir / run_id / "summary.json"
        if not ex_path.exists():
            return None
        return json.loads(ex_path.read_text(encoding="utf-8"))

    def save_discrepancy(self, case_id: str, run_a: str, run_b: str, payload: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO discrepancies (case_id, run_a, run_b, created_at_utc, payload_json)
                VALUES (?, ?, ?, datetime('now'), ?)
                """,
                (case_id, run_a, run_b, json.dumps(payload, default=str)),
            )

    def list_discrepancies(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT payload_json FROM discrepancies ORDER BY created_at_utc DESC LIMIT ?", (limit,)
            ).fetchall()
        return [json.loads(r["payload_json"]) for r in rows]
