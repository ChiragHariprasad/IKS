"""Acquire official IMD PAC 0.0001" Nirayana longitude PDFs (2025-12-29..2027-01-11) and SMRS metro PDFs (2025-12-15..2027-01-18) into verified golden JSON."""
from __future__ import annotations

import hashlib
import json
import re
import ssl
import subprocess
import tempfile
import urllib.request
from pathlib import Path

import certifi

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "data" / "golden_vectors" / "imd_1947_1948_out_of_sample.json"

NIRL_BASE = "https://packolkata.imd.gov.in/download/nirlon"
SMRS_BASE = "https://packolkata.imd.gov.in/download/smrs"
SMRS_STATIONS = ["Chennai", "Delhi", "Kolkata", "Mumbai", "Ujjain"]


def main() -> None:
    ctx = ssl.create_default_context(cafile=certifi.where())
    tmp = Path(tempfile.mkdtemp(prefix="imd_oos_"))

    def fetch_pdf(url: str, name: str) -> tuple[str, str]:
        data = urllib.request.urlopen(
            urllib.request.Request(url, headers={"User-Agent": "BeyondPanchanga/0.1"}),
            context=ctx,
            timeout=30,
        ).read()
        p = tmp / name
        p.write_bytes(data)
        txt = subprocess.check_output(
            ["pdftotext", "-layout", str(p), "-"],
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return txt, hashlib.sha256(data).hexdigest()

    def parse_nirlon(txt: str) -> dict[str, float]:
        MON = {
            "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
            "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
        }
        out: dict[str, float] = {}
        for l in txt.splitlines():
            m = re.match(r"\s*(\d+)\s+(\d+)\s+([0-9.]+)\s+(202[567])\s+([A-Z]{3})\s+(\d+)", l)
            if m:
                d, mn, sc = int(m.group(1)), int(m.group(2)), float(m.group(3))
                yr, mo, dy = int(m.group(4)), MON[m.group(5)], int(m.group(6))
                out[f"{yr:04d}-{mo:02d}-{dy:02d}"] = d + mn / 60.0 + sc / 3600.0
        return out

    sun_txt, sun_sha = fetch_pdf(f"{NIRL_BASE}/Sun.pdf", "Sun.pdf")
    moon_txt, moon_sha = fetch_pdf(f"{NIRL_BASE}/Moon.pdf", "Moon.pdf")
    sun_map = parse_nirlon(sun_txt)
    moon_map = parse_nirlon(moon_txt)
    nirl_days = [
        {
            "gregorian_date": ds,
            "saka_year": 1947 if ds < "2026-03-22" else 1948,
            "sun_nirayana_deg": sun_map[ds],
            "moon_nirayana_deg": moon_map[ds],
        }
        for ds in sorted(set(sun_map) & set(moon_map))
    ]

    smrs_data: dict[str, dict] = {}
    for st in SMRS_STATIONS:
        txt, sha = fetch_pdf(f"{SMRS_BASE}/{st}.pdf", f"{st}.pdf")
        m_loc = re.search(r"Longitude\s*:\s*([0-9.]+)\s*E\s*Latitude\s*:\s*([0-9.]+)\s*N", txt, re.I)
        lon_e = float(m_loc.group(1)) if m_loc else None
        lat_n = float(m_loc.group(2)) if m_loc else None
        rows = []
        for l in txt.splitlines():
            m = re.match(
                r"\s*(202[567])/\s*(\d+)/\s*(\d+)\s+(?:-----|\d+-\s*\d+)\s+(?:-----|\d+-\s*\d+)\s+(\d+-\s*\d+)\s+(\d+-\s*\d+)",
                l,
            )
            if m:
                y, mo, dy = int(m.group(1)), int(m.group(2)), int(m.group(3))
                sh, sm = map(int, m.group(4).replace(" ", "").split("-"))
                eh, em = map(int, m.group(5).replace(" ", "").split("-"))
                ds = f"{y:04d}-{mo:02d}-{dy:02d}"
                rows.append(
                    {
                        "gregorian_date": ds,
                        "saka_year": 1947 if ds < "2026-03-22" else 1948,
                        "sunrise_ist_hours": sh + sm / 60.0,
                        "sunset_ist_hours": eh + em / 60.0,
                    }
                )
        smrs_data[st] = {
            "source_url": f"{SMRS_BASE}/{st}.pdf",
            "pdf_sha256": sha,
            "printed_latitude_deg": lat_n,
            "printed_longitude_deg": lon_e,
            "rows": rows,
        }

    payload = {
        "source_portal": "https://packolkata.imd.gov.in/",
        "nirlon_precision_arcsec": 0.0001,
        "sun_pdf_url": f"{NIRL_BASE}/Sun.pdf",
        "sun_pdf_sha256": sun_sha,
        "moon_pdf_url": f"{NIRL_BASE}/Moon.pdf",
        "moon_pdf_sha256": moon_sha,
        "nirlon_daily_0h_tt": nirl_days,
        "smrs_stations": smrs_data,
    }
    OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Saved {len(nirl_days)} nirlon days and {len(smrs_data)} SMRS stations to {OUT_PATH}")


if __name__ == "__main__":
    main()
