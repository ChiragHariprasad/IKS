"""Field-by-field comparison of daily records produced on two platforms (no hashing, no rounding).

python -m beyond_panchanga.benchmark.repro_runner ROOT ENGINE PROFILE 120 --include-records > a.json   (on each platform)
python scripts/compare_platform_records.py windows_dir linux_dir
"""
from __future__ import annotations

import json
import platform
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def walk(a, b, path, diffs, counts):
    if isinstance(a, dict) and isinstance(b, dict) and a.keys() == b.keys():
        for k in a:
            walk(a[k], b[k], k if k not in ("jd_ut",) else f"{path}.jd_ut", diffs, counts)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for x, y in zip(a, b):
            walk(x, y, path, diffs, counts)
    elif isinstance(a, float) and isinstance(b, float):
        d = abs(a - b)
        unit = "time_us" if "jd" in path or "jd" in path.split(".")[-1] else "angle_uas" if path.endswith("_deg") and "derivative" not in path else "other"
        d = min(d, 360 - d) if unit == "angle_uas" and d > 180 else d
        diffs[unit].append(d * (86400e6 if unit == "time_us" else 3600e6 if unit == "angle_uas" else 1))
    else:
        counts["discrete"] += 1
        if a != b:
            kind = "timestamp_text" if isinstance(a, str) and "T" in a and ":" in a else "label"
            counts[f"different_{kind}"] += 1


def main() -> None:
    win, lin = Path(sys.argv[1]), Path(sys.argv[2])
    out = {"windows": platform.platform(), "engines": {}}
    for f in sorted(win.glob("*.json")):
        a, b = json.loads(f.read_text(encoding="utf-8")), json.loads((lin / f.name).read_text(encoding="utf-8"))
        diffs, counts = defaultdict(list), defaultdict(int)
        walk(a["records"], b["records"], "", diffs, counts)
        out["engines"][a["engine_id"]] = {
            "days": a["days_evaluated"], "discrete_fields": counts["discrete"], "different_labels": counts["different_label"],
            "different_timestamp_strings": counts["different_timestamp_text"], "continuous_fields": sum(map(len, diffs.values())),
            "max_time_difference_us": max(diffs["time_us"]), "max_angle_difference_uas": max(diffs["angle_uas"]),
            "quantized_hash_equal": a["quantized_sha256"] == b["quantized_sha256"], "strict_hash_equal": a["strict_sha256"] == b["strict_sha256"],
            "median_day_ms": [a["median_day_ms"], b["median_day_ms"]]}
    (ROOT / "results/processed/e7_cross_platform_fields.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
