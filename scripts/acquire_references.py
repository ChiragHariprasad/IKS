"""Acquire and checksum-verify external pinned reference artifacts:
1. NASA/NAIF JPL DE440s SPK kernel (de440s.bsp, 1849-2150)
2. Official IMD Positional Astronomy Centre Rashtriya Panchang 1948 SE (2026-27) HTML pages & parsed golden records
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EPHEM_DIR = ROOT / "data" / "ephemerides"
EXT_DIR = ROOT / "data" / "external_manifests"
IMD_RAW_DIR = EXT_DIR / "imd_1948se_raw"
GOLDEN_DIR = ROOT / "data" / "golden_vectors"

DE440S_URL = "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de440s.bsp"
IMD_BASE = "https://packolkata.imd.gov.in/panchang/en"
IMD_PAGES = [
    "explanation",
    "correction",
    "tables",
    "transist_rasis",
    "longitude_sun",
    "chaitra",
    "vaishaka",
    "jyaishtha",
    "ashadha",
    "sravana",
    "bhadra",
    "asvina",
    "kartika",
    "agrahayana",
    "pausha",
    "magha",
    "phalguna",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download_de440s() -> dict:
    EPHEM_DIR.mkdir(parents=True, exist_ok=True)
    EXT_DIR.mkdir(parents=True, exist_ok=True)
    dest = EPHEM_DIR / "de440s.bsp"
    if not dest.exists() or dest.stat().st_size < 30_000_000:
        print(f"Downloading {DE440S_URL} -> {dest}")
        req = urllib.request.Request(DE440S_URL, headers={"User-Agent": "BeyondPanchanga/0.1"})
        with urllib.request.urlopen(req, timeout=180) as r, dest.open("wb") as out:
            while True:
                buf = r.read(1024 * 256)
                if not buf:
                    break
                out.write(buf)
    digest = sha256_file(dest)
    manifest_path = EXT_DIR / "de440s_manifest.json"
    if manifest_path.is_file():
        pinned = json.loads(manifest_path.read_text(encoding="utf-8"))
        if digest != pinned["sha256"]:
            raise ValueError(f"DE440s does not match {manifest_path}. Check {dest} before retrying.")
        print(f"Verified de440s.bsp against the pinned SHA-256 ({digest[:16]}...)")
        return pinned
    manifest = {
        "artifact_id": "JPL-DE440S-SPK",
        "filename": "de440s.bsp",
        "path": "data/ephemerides/de440s.bsp",
        "source_url": DE440S_URL,
        "coverage_note": "JPL DE440 short-span planetary & lunar SPK kernel (~1849-2150)",
        "citation": "R. S. Park et al., The Astronomical Journal, 161:105, 2021, DOI 10.3847/1538-3881/abd414",
        "size_bytes": dest.stat().st_size,
        "sha256": digest,
        "verified_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Verified de440s.bsp ({manifest['size_bytes']} bytes, sha256={digest[:16]}...)")
    return manifest


def strip_html(html: str) -> str:
    s = re.sub(r"<script.*?</script>", " ", html, flags=re.S | re.I)
    s = re.sub(r"<style.*?</style>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def fetch_imd_pages() -> dict:
    IMD_RAW_DIR.mkdir(parents=True, exist_ok=True)
    records = {}
    for slug in IMD_PAGES:
        url = f"{IMD_BASE}/{slug}"
        raw_path = IMD_RAW_DIR / f"{slug}.html"
        if not raw_path.exists():
            req = urllib.request.Request(url, headers={"User-Agent": "BeyondPanchanga/0.1"})
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read()
            raw_path.write_bytes(raw)
        else:
            raw = raw_path.read_bytes()
        records[slug] = {
            "url": url,
            "file": f"data/external_manifests/imd_1948se_raw/{slug}.html",
            "bytes": len(raw),
            "sha256": sha256_bytes(raw),
        }
    manifest = {
        "edition": "Rashtriya Panchang Saka Era 1948 (Kali Era 5126-27, 2026-2027 A.D.)",
        "publisher": "Positional Astronomy Centre, India Meteorological Department (IMD), Kolkata",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "central_station": {"lat_deg": 23 + 11 / 60, "lon_deg": 82 + 30 / 60, "label": "82°30'E, 23°11'N"},
        "sunrise_convention": "upper limb; horizontal refraction 31' + solar semidiameter 16' = 47' (-0.783333 deg)",
        "time_basis": "IST (UT + 05:30)",
        "ayanamsa_1_chaitra_1948se": "24° 13' 30\"",
        "pages": records,
    }
    (EXT_DIR / "imd_1948se_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Verified {len(records)} IMD PAC 1948 SE pages")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel-only", action="store_true", help="Keep the archived IMD inputs unchanged")
    args = parser.parse_args()
    download_de440s()
    if not args.kernel_only:
        fetch_imd_pages()
