#!/usr/bin/env python3
"""Extract UT1-UTC (DUT1) and Delta-T over the Saka 1948 benchmark window from pinned IERS finals2000A.all.

Fixed-width format (IERS Rapid Service / USNO finals2000A.all, 1-indexed columns):
  1-6   : YY MM DD
  8-15  : MJD
  58    : Bulletin A UT1-UTC flag ('I' = measured/rapid+final, 'P' = predicted)
  59-68 : UT1-UTC in seconds
  155-165: Bulletin B final UT1-UTC (populated for final C04/Bulletin B epochs)
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

TT_MINUS_UTC = 69.184  # Valid since 2017-01-01 (TAI-UTC=37 s + 32.184 s; no leap sec end-2026)
MJD0 = 61121.0  # 2026-03-22 00:00 (JD 2461121.5)
MJD1 = MJD0 + 364.0  # 2027-03-21 (365 daily epochs)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_finals(path: Path) -> list[tuple[float, str, float, bool, str]]:
    rows: list[tuple[float, str, float, bool, str]] = []
    with path.open("r", encoding="ascii", errors="ignore") as f:
        for line in f:
            if len(line) < 68:
                continue
            try:
                mjd = float(line[7:15])
                flag = line[57].strip()
                dut1 = float(line[58:68])
                yy, mm, dd = int(line[0:2]), int(line[2:4]), int(line[4:6])
                date_iso = f"{2000 + yy:04d}-{mm:02d}-{dd:02d}"
            except ValueError:
                continue
            has_bul_b = len(line) >= 165 and bool(line[154:165].strip())
            if flag in ("I", "P"):
                rows.append((mjd, flag, dut1, has_bul_b, date_iso))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description="Extract DUT1/Delta-T summary over Saka 1948.")
    ap.add_argument("finals", nargs="?", default="data/eop/finals2000A.all")
    ap.add_argument("--out", default="data/eop/dut1_window.json")
    args = ap.parse_args()

    finals_path = Path(args.finals)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    rows = [r for r in parse_finals(finals_path) if MJD0 <= r[0] <= MJD1]
    assert len(rows) >= 365, f"Expected >= 365 rows in MJD [{MJD0}, {MJD1}], got {len(rows)}"
    mjd = np.array([r[0] for r in rows])
    flag = np.array([r[1] for r in rows])
    dut1 = np.array([r[2] for r in rows])
    dT = TT_MINUS_UTC - dut1

    i0 = int(np.argmin(np.abs(mjd - MJD0)))
    i_min = int(dut1.argmin())
    i_max = int(dut1.argmax())
    measured_mask = flag == "I"
    pred_mask = flag == "P"
    bul_b_mask = np.array([r[3] for r in rows], dtype=bool)
    rapid_only_mask = measured_mask & (~bul_b_mask)
    dates_iso = [r[4] for r in rows]

    out = {
        "source_file": str(finals_path).replace("\\", "/"),
        "source_url": "https://maia.usno.navy.mil/ser7/finals2000A.all",
        "sha256": sha256_file(finals_path),
        "size_bytes": finals_path.stat().st_size,
        "snapshot_date_iso": max((d for d, f_m in zip(dates_iso, measured_mask) if f_m), default=dates_iso[-1]),
        "iers_algorithm_note": "Bulletin A snapshot incorporates IERS Message No. 566 (2026-10-15) Kalman smoother & weighted cubic spline update",
        "tt_minus_utc_sec": TT_MINUS_UTC,
        "mjd_start": float(mjd.min()),
        "mjd_end": float(mjd.max()),
        "n_days": len(rows),
        "dut1_on_2026_03_22_s": float(dut1[i0]),
        "dT_on_2026_03_22_s": float(dT[i0]),
        "dut1_min_s": float(dut1[i_min]),
        "dut1_min_mjd": float(mjd[i_min]),
        "dut1_max_s": float(dut1[i_max]),
        "dut1_max_mjd": float(mjd[i_max]),
        "dT_min_s": float(dT.min()),
        "dT_max_s": float(dT.max()),
        "status_counts": {k: int((flag == k).sum()) for k in sorted(set(flag))},
        "bulletin_b_final_days": int(bul_b_mask.sum()),
        "bulletin_a_rapid_only_days": int(rapid_only_mask.sum()),
        "last_bulletin_b_mjd": float(mjd[bul_b_mask].max()) if bul_b_mask.any() else None,
        "last_bulletin_b_date": max((d for d, b in zip(dates_iso, bul_b_mask) if b), default=None),
        "last_measured_mjd": float(mjd[measured_mask].max()) if measured_mask.any() else None,
        "first_predicted_mjd": float(mjd[pred_mask].min()) if pred_mask.any() else None,
    }
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
