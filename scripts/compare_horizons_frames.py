"""Separate ephemeris differences from frame differences in the DE440s vs JPL Horizons (DE441) comparison.

Step 1 compares geometric geocentric ICRF vectors, where no precession-nutation model enters.
Step 2 rotates one apparent DE440s direction with IAU 2006/2000A and with IAU 1976/1980 and compares
both with the ecliptic-of-date longitudes that Horizons prints.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from pathlib import Path

import erfa
import numpy as np
from skyfield.framelib import ecliptic_frame

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.time.scales import wrap_180

ROOT = Path(__file__).resolve().parents[1]
VECTORS = ROOT / "data/golden_vectors/jpl_horizons_icrf_vectors.json"


def fetch(command: str) -> dict:
    query = {"format": "json", "COMMAND": f"'{command}'", "EPHEM_TYPE": "'VECTORS'", "CENTER": "'500@399'",
             "REF_PLANE": "'FRAME'", "REF_SYSTEM": "'ICRF'", "START_TIME": "'2026-03-22'", "STOP_TIME": "'2027-03-21'",
             "STEP_SIZE": "'1 d'", "VEC_TABLE": "'1'", "VEC_CORR": "'NONE'", "OUT_UNITS": "'KM-S'", "CSV_FORMAT": "'YES'"}
    url = "https://ssd.jpl.nasa.gov/api/horizons.api?" + urllib.parse.urlencode(query)
    text = json.loads(urllib.request.urlopen(url, timeout=120).read())["result"]
    rows = [r.split(",") for r in text.split("$$SOE")[1].split("$$EOE")[0].strip().splitlines()]
    return {"jd_tdb": [float(r[0]) for r in rows], "xyz_km": [[float(v) for v in r[2:5]] for r in rows]}


def stats(x: np.ndarray) -> dict:
    return {"mean": float(np.mean(x)), "mae": float(np.mean(np.abs(x))), "max_abs": float(np.max(np.abs(x)))}


def main() -> None:
    if not VECTORS.exists():
        payload = {"source": "JPL Horizons API, DE441, geometric geocentric ICRF positions, TDB", "sun": fetch("10"), "moon": fetch("301")}
        VECTORS.write_text(json.dumps(payload), encoding="utf-8")
    vec = json.loads(VECTORS.read_text(encoding="utf-8"))
    epochs = json.loads((ROOT / "data/golden_vectors/jpl_horizons_2026_sample.json").read_text(encoding="utf-8"))["epochs"]
    engine = get_engine("skyfield_de440s", ROOT)
    jd_tt = np.array([e["jd_tt"] for e in epochs])
    t = engine.ts.tt_jd(jd_tt)
    earth = engine.earth.at(t)
    bias_prec_nut_80 = erfa.pnm80(2400000.5, jd_tt - 2400000.5)
    eps80 = erfa.obl80(2400000.5, jd_tt - 2400000.5) + erfa.nut80(2400000.5, jd_tt - 2400000.5)[1]
    out = {"n_epochs": len(epochs)}
    for body, target in (("sun", engine.sun), ("moon", engine.moon)):
        h = np.array(vec[body]["xyz_km"]).T
        g = (target - engine.earth).at(engine.ts.tdb_jd(np.array(vec[body]["jd_tdb"]))).position.km
        sep = np.degrees(np.arctan2(np.linalg.norm(np.cross(g.T, h.T), axis=1), np.sum(g * h, axis=0))) * 3600e3
        apparent = earth.observe(target).apparent()
        printed = np.array([e[f"{body}_ecl_lon_deg"] for e in epochs])
        modern = np.asarray(wrap_180(apparent.frame_latlon(ecliptic_frame)[1].degrees - printed)) * 3600
        p = np.einsum("nij,jn->ni", bias_prec_nut_80, apparent.position.km)
        lon80 = np.degrees(np.arctan2(p[:, 1] * np.cos(eps80) + p[:, 2] * np.sin(eps80), p[:, 0]))
        old = np.asarray(wrap_180(lon80 - printed)) * 3600
        out[body] = {"icrf_vector_separation_mas": stats(sep), "range_difference_m": stats((np.linalg.norm(g, axis=0) - np.linalg.norm(h, axis=0)) * 1e3),
                     "iau2006_2000a_minus_horizons_arcsec": stats(modern), "iau1976_1980_minus_horizons_arcsec": stats(old)}
    (ROOT / "results/processed/e2_horizons_frames.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
