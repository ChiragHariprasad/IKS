"""Isolated OS subprocess benchmark worker for E7 determinism and peak RSS measurement (F13)."""
from __future__ import annotations

import json
import math
import os
import platform
import sys
import time
import tracemalloc
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import psutil

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.calendar import evaluate_civil_day
from beyond_panchanga.events import find_conjunctions, find_solar_ingresses
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.provenance import sha256_json
from beyond_panchanga.time import gregorian_to_jd, load_benchmark_locations


def compare_records(left: Any, right: Any, tolerances: dict[str, float]) -> list[str]:
    """Return differing paths; numeric tolerances use the units of each named field."""
    if any(not math.isfinite(value) or value < 0 for value in tolerances.values()):
        raise ValueError("Tolerances must be finite and non-negative")
    differences: list[str] = []

    def visit(a: Any, b: Any, path: str) -> None:
        if type(a) is not type(b):
            differences.append(path)
        elif isinstance(a, dict):
            for key in sorted(a.keys() | b.keys()):
                child = f"{path}.{key}" if path else key
                if key not in a or key not in b:
                    differences.append(child)
                else:
                    visit(a[key], b[key], child)
        elif isinstance(a, list):
            for i in range(max(len(a), len(b))):
                child = f"{path}[{i}]"
                if i >= len(a) or i >= len(b):
                    differences.append(child)
                else:
                    visit(a[i], b[i], child)
        elif isinstance(a, float) and path in tolerances:
            if not math.isfinite(a) or not math.isfinite(b) or abs(a - b) > tolerances[path]:
                differences.append(path)
        elif a != b:
            differences.append(path)

    visit(left, right, "")
    return differences


def quantize_value(obj: Any) -> Any:
    """Round continuous JDs to 1e-9 d (~0.09 ms) and other floats to 1e-8 for cross-platform hash checks."""
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for k, v in obj.items():
            if isinstance(v, float):
                out[k] = round(v, 9 if "jd" in k else 8)
            else:
                out[k] = quantize_value(v)
        return out
    if isinstance(obj, list):
        return [quantize_value(x) for x in obj]
    return obj


def run_single_isolated(
    root: Path, engine_id: str, profile_id: str, n_days: int = 120, include_records: bool = False
) -> dict[str, Any]:
    reg = ProfileRegistry(root / "data" / "profiles")
    locs = load_benchmark_locations(root)
    central = locs["IMD_Central_Station"]
    delhi = locs["Delhi"]
    eng = get_engine(engine_id, root)
    prof = reg.get(profile_id)

    d0 = date(2026, 3, 22)
    jd_span0 = gregorian_to_jd(2026, 2, 15.0)
    jd_span1 = gregorian_to_jd(2027, 4, 25.0)
    conjs = find_conjunctions(eng, prof, jd_span0, jd_span1, central.location_id)
    ings = find_solar_ingresses(eng, prof, jd_span0, jd_span1, central.location_id)

    latencies_ms: list[float] = []
    out_records: list[dict[str, Any]] = []
    tracemalloc.start()
    for i in range(n_days):
        loc_i = central if i < n_days // 2 else delhi
        t0 = time.perf_counter()
        rec = evaluate_civil_day(eng, prof, d0 + timedelta(days=3 * i), loc_i, conjs, ings)
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)
        out_records.append(rec.model_dump(mode="json"))
    _, peak_py_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    mi = psutil.Process(os.getpid()).memory_info()
    if hasattr(mi, "peak_wset"):
        peak_rss_bytes = int(mi.peak_wset)
    elif sys.platform != "win32":
        import resource

        raw_ru = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        peak_rss_bytes = int(raw_ru if platform.system() == "Darwin" else raw_ru * 1024)
    else:
        peak_rss_bytes = int(mi.rss)
    total_sec = sum(latencies_ms) / 1000.0
    strict_hash = sha256_json(out_records)
    quant_hash = sha256_json(quantize_value(out_records))
    result = {
        "engine_id": engine_id,
        "profile_id": profile_id,
        "days_evaluated": n_days,
        "strict_sha256": strict_hash,
        "quantized_sha256": quant_hash,
        "median_day_ms": float(np.median(latencies_ms)),
        "p95_day_ms": float(np.percentile(latencies_ms, 95)),
        "events_per_sec": float(n_days / total_sec) if total_sec > 0 else 0.0,
        "peak_rss_mb": float(peak_rss_bytes / (1024.0 * 1024.0)),
        "peak_py_heap_mb": float(peak_py_bytes / (1024.0 * 1024.0)),
    }
    if include_records:
        result["records"] = out_records
    return result


if __name__ == "__main__":
    root_path = Path(sys.argv[1]).resolve()
    eng_id = sys.argv[2]
    prof_id = sys.argv[3]
    days = int(sys.argv[4]) if len(sys.argv) > 4 else 120
    print(json.dumps(run_single_isolated(root_path, eng_id, prof_id, days, "--include-records" in sys.argv[5:])))
