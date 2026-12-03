"""W3C PROV-DM aligned provenance models, immutable run manifests, and source ledger access."""
from __future__ import annotations

import csv
import hashlib
import json
import platform
import subprocess
from datetime import datetime, timezone
from enum import StrEnum
from importlib import metadata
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
    dataset_checksums: dict[str, str] = Field(default_factory=dict)
    environment_metadata: dict[str, Any] = Field(default_factory=dict)
    solver_config: dict[str, Any]
    inputs_summary: dict[str, Any]
    seed: int | None = None
    status: str = "completed"
    canonical_output_sha256: str = ""
    content_addressed_id: str = ""
    ledger_chain_hash: str = ""
    output_artifacts: list[ArtifactRecord] = Field(default_factory=list)
    manifest_sha256: str = ""

    def compute_manifest_hash(self) -> str:
        payload = self.model_dump(exclude={"manifest_sha256", "ledger_chain_hash"})
        raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()


def _collect_skyfield_eop_metadata() -> dict[str, Any]:
    """Pin bundled Skyfield IERS/Delta-T/Nutation tables with SHA-256 and date bounds."""
    out: dict[str, Any] = {}
    try:
        import numpy as np
        import skyfield

        sf_data = Path(skyfield.__file__).resolve().parent / "data"
        files_info: dict[str, Any] = {}
        for fname in ("iers.npz", "delta_t.npz", "nutation.npz"):
            fp = sf_data / fname
            if fp.exists():
                files_info[fname] = {
                    "size_bytes": fp.stat().st_size,
                    "sha256": sha256_file(fp),
                }
        out["skyfield_builtin_files"] = files_info

        iers_fp = sf_data / "iers.npz"
        if iers_fp.exists():
            from skyfield.api import load

            ts = load.timescale(builtin=True)
            d = np.load(iers_fp)
            tt_jd = d["tt_jd_minus_arange"] + np.arange(len(d["tt_jd_minus_arange"]))
            out["iers_start_utc"] = ts.tt_jd(float(tt_jd[0])).utc_iso()
            out["iers_end_utc"] = ts.tt_jd(float(tt_jd[-1])).utc_iso()
            out["last_leap_utc"] = ts.tt_jd(float(d["leap_dates"][-1])).utc_iso()
            out["last_leap_tai_minus_utc_sec"] = float(d["leap_offsets"][-1])
            out["tt_minus_utc_sec_2026"] = float(d["leap_offsets"][-1]) + 32.184
    except Exception as exc:
        out["error"] = str(exc)
    return out


def collect_environment_metadata(root: Path | None = None) -> dict[str, Any]:
    pkgs = {}
    for name in ("skyfield", "astronomy-engine", "astropy", "scipy", "numpy", "pydantic", "tzdata"):
        try:
            pkgs[name] = metadata.version(name)
        except Exception:
            pkgs[name] = "unavailable"
    env: dict[str, Any] = {
        "os_system": platform.system(),
        "os_release": platform.release(),
        "os_version": platform.version(),
        "machine_arch": platform.machine(),
        "python_version": platform.python_version(),
        "packages": pkgs,
        "iers_eop": _collect_skyfield_eop_metadata(),
    }
    if root is not None:
        hor_path = root / "data" / "golden_vectors" / "jpl_horizons_2026_sample.json"
        if hor_path.exists():
            try:
                hor = json.loads(hor_path.read_text(encoding="utf-8"))
                if "eop_version" in hor:
                    env["iers_eop"]["jpl_horizons_eop"] = hor["eop_version"]
            except Exception:
                pass
    return env


def collect_dataset_checksums(root: Path) -> dict[str, str]:
    targets = [
        root / "data" / "ephemerides" / "de440s.bsp",
        root / "data" / "benchmark" / "manifest.json",
        root / "data" / "benchmark" / "e4_heldout_scenarios.json",
        root / "data" / "golden_vectors" / "imd_1948se_daily.json",
        root / "data" / "golden_vectors" / "imd_1948se_transits.json",
        root / "data" / "golden_vectors" / "imd_1948se_longitudes.json",
        root / "data" / "golden_vectors" / "jpl_horizons_2026_sample.json",
    ]
    out: dict[str, str] = {}
    for p in targets:
        if p.exists():
            out[str(p.relative_to(root)).replace("\\", "/")] = sha256_file(p)
    return out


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
