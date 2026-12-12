"""Shared paths, hashing and experiment manifests for the final validation package."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import platform
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/final_validation"
CACHE = ROOT / "tmp/final_validation_cache"  # git-ignored, deterministic, safe to delete
for p in (ROOT / "scripts", ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout


def source_hash() -> str:
    """One hash over every Python and profile file that can change a result."""
    h = hashlib.sha256()
    for base, pat in (("src", "*.py"), ("scripts", "*.py"), ("scripts", "*.mjs"), ("scripts", "*.lisp"), ("tests", "*.py"), ("data/profiles", "*.yaml")):
        for f in sorted((ROOT / base).rglob(pat)):
            h.update(f.relative_to(ROOT).as_posix().encode() + f.read_bytes())
    return h.hexdigest()


def clean(x):
    """JSON-safe copy: numpy scalars to Python, non-finite floats to null."""
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        return [clean(v) for v in x]
    if isinstance(x, np.ndarray):
        return clean(x.tolist())
    if isinstance(x, np.generic):
        x = x.item()
    if isinstance(x, float) and not math.isfinite(x):
        return None
    return x


def write_json(rel: str, data) -> Path:
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(clean(data), indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return p


def write_csv(rel: str, rows: list[dict]) -> Path:
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    cols = list(dict.fromkeys(k for r in rows for k in r))
    with p.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols or ["no_rows"], lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: json.dumps(clean(v), ensure_ascii=False) if isinstance(v, (dict, list, tuple)) else v for k, v in r.items()})
    return p


def write_text(rel: str, text: str) -> Path:
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text.rstrip() + "\n", encoding="utf-8", newline="\n")
    return p


def read_json(rel: str):
    return json.loads((OUT / rel).read_text(encoding="utf-8"))


def deps() -> dict[str, str]:
    out = {"python": platform.python_version()}
    for n in ("numpy", "scipy", "skyfield", "jplephem", "astropy", "pyerfa", "astronomy-engine", "pandas", "pyarrow", "pydantic", "matplotlib", "pytest", "hypothesis", "pyswisseph", "coverage"):
        try:
            out[n] = version(n)
        except PackageNotFoundError:
            out[n] = "not installed"
    return out


@contextmanager
def experiment(exp_id: str, task: str, question: str, *, inputs=(), roles=None, seed=None, frozen=None, hypotheses=None, tolerances=None, statistics="none", limitations=()):
    """Write the manifest before the run (frozen configuration) and complete it afterwards."""
    path = f"manifests/{exp_id}.json"
    m = {"experiment_id": exp_id, "task": task, "research_question": question, "started_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
         "code_revision": git("rev-parse", "HEAD").strip(), "working_tree_patch_sha256": hashlib.sha256(git("diff", "HEAD", "--", "src", "scripts", "tests", "data").encode()).hexdigest(),
         "source_sha256": source_hash(), "datasets": {str(p): sha(ROOT / p) for p in inputs}, "input_roles": roles or {}, "dependencies": deps(), "platform": platform.platform(),
         "random_seed": seed, "frozen_parameters": frozen or {}, "candidate_hypotheses": hypotheses or [], "tolerances": tolerances or {}, "statistical_method": statistics,
         "command": [sys.executable, *sys.orig_argv[1:]], "outputs": [], "known_limitations": list(limitations), "exit_status": "running"}
    write_json(path, m)
    t0, before = time.perf_counter(), time.time() - 1
    try:
        yield m
        m["exit_status"] = "ok"
    except BaseException as e:
        m["exit_status"] = f"failed: {type(e).__name__}: {e}"
        raise
    finally:
        m["runtime_s"] = round(time.perf_counter() - t0, 2)
        if not m["outputs"]:
            m["outputs"] = sorted(f.relative_to(OUT).as_posix() for f in OUT.rglob("*") if f.is_file() and f.stat().st_mtime >= before and "manifests" not in f.parts)
        write_json(path, m)
