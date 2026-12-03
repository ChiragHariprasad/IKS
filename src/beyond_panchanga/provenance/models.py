"""W3C PROV-DM aligned provenance models, immutable run manifests, and source ledger access."""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class EvidenceStatus(StrEnum):
    DOCUMENTED = "documented"
    INFERRED = "inferred"
    EXPERIMENTAL_ASSUMPTION = "experimental_assumption"
    UNRESOLVED = "unresolved"
    DISPUTED = "disputed"


class SourceDocument(BaseModel):
    id: str
    title: str
    author_or_editor: str
    year: int | str
    publisher: str
    doi_or_url: str
    source_type: str
    edition_or_version: str
    rights_or_license: str
    acquired_checksum: str | None = None


class SourcePassage(BaseModel):
    passage_id: str
    source_document_id: str
    locator: str
    original_text: str | None = None
    translation: str
    transcription_notes: str | None = None
    verified: bool = True


class EvidenceAssertion(BaseModel):
    assertion_id: str
    source_doc_id: str
    passage_locator: str
    profile_id: str
    field_path: str
    claimed_value: str
    unit_or_type: str
    status: EvidenceStatus
    reviewer: str
    notes: str = ""


class ArtifactRecord(BaseModel):
    path: str
    format: str
    sha256: str
    size_bytes: int
    role: str


class RunManifest(BaseModel):
    run_id: str
    created_at_utc: str
    experiment_id: str | None = None
    is_exploratory: bool = False
    profile_ids_and_hashes: dict[str, str]
    engine_ids_and_versions: dict[str, str]
    code_git_commit: str
    lockfile_sha256: str
    python_version: str
    ephemeris_manifest: dict[str, Any]
    dataset_version_hash: str | None = None
    solver_config: dict[str, Any]
    inputs_summary: dict[str, Any]
    seed: int | None = None
    status: str = "completed"
    output_artifacts: list[ArtifactRecord] = Field(default_factory=list)
    manifest_sha256: str = ""

    def compute_manifest_hash(self) -> str:
        payload = self.model_dump(exclude={"manifest_sha256"})
        raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()


def sha256_json(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def get_git_commit(root: Path) -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, stderr=subprocess.DEVNULL, text=True
        ).strip()
        return out or "uncommitted"
    except Exception:
        return "uncommitted"


def load_evidence_ledger(root: Path) -> list[EvidenceAssertion]:
    csv_path = root / "research" / "source_register" / "evidence_ledger.csv"
    assertions: list[EvidenceAssertion] = []
    if not csv_path.exists():
        return assertions
    with csv_path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            assertions.append(
                EvidenceAssertion(
                    assertion_id=row["assertion_id"],
                    source_doc_id=row["source_doc_id"],
                    passage_locator=row["passage_locator"],
                    profile_id=row["profile_id"],
                    field_path=row["field_path"],
                    claimed_value=row["claimed_value"],
                    unit_or_type=row["unit_or_type"],
                    status=EvidenceStatus(row["status"]),
                    reviewer=row["reviewer"],
                    notes=row.get("notes", ""),
                )
            )
    return assertions


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
