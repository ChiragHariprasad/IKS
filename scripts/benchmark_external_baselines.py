"""Benchmark external Panchanga software proxies (SwissEph SE_SIDM_LAHIRI/TRUE_CITRA and Astronomy Engine) against IMD 1948 SE.

Run via: `uv run --with pyswisseph python scripts/benchmark_external_baselines.py`
to keep GPL/AGPL Swiss Ephemeris strictly outside pyproject.toml / uv.lock runtime dependencies.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

import numpy as np
import swisseph as swe
from scipy.optimize import brentq

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.events import find_nakshatra_boundaries, find_tithi_boundaries, find_yoga_boundaries
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time import gregorian_to_jd, wrap_180, wrap_360

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "results" / "processed" / "external_baselines_summary.json"


def _parse_all_hm(tok: str) -> list[float]:
    return [int(m.group(1)) + int(m.group(2)) / 60.0 for m in re.finditer(r"(\d{1,2})\s*[-:]\s*(\d{2})", tok)]


def _eval_event_metrics(pred_jds: list[float], daily_golden: list[dict[str, Any]], key: str) -> dict[str, Any]:
    pub = []
    for rec in daily_golden:
        y, m, d = map(int, rec["gregorian_date"].split("-"))
        jd0 = gregorian_to_jd(y, m, float(d)) - 5.5 / 24.0
        for h in _parse_all_hm(rec[key]):
            pub.append(jd0 + h / 24.0)
    pub.sort()
    used: set[int] = set()
    errs: list[float] = []
    for tp in pub:
        cand = [(i, p) for i, p in enumerate(pred_jds) if i not in used and abs(p - tp) < 0.08]
        if cand:
            bi, bp = min(cand, key=lambda x: abs(x[1] - tp))
            used.add(bi)
            errs.append((bp - tp) * 86400.0)
    a = np.asarray(errs, dtype=float)
    return {
        "n_events": int(len(a)),
        "signed_mean_s": float(np.mean(a)),
        "sd_s": float(np.std(a, ddof=1)),
        "mae_s": float(np.mean(np.abs(a))),
        "max_abs_s": float(np.max(np.abs(a))),
        "n_exceed_30s": int(np.sum(np.abs(a) > 30.0)),
    }


def main() -> None:
    reg = ProfileRegistry(ROOT / "data" / "profiles")
    imd_prof = reg.get("imd_pac_variable_ayanamsa_de440_v1")
    ae = get_engine("astronomy_engine_vsop", ROOT)
    de440 = get_engine("skyfield_de440s", ROOT)
    daily_golden = json.loads((ROOT / "data" / "golden_vectors" / "imd_1948se_daily.json").read_text(encoding="utf-8"))
    lons_golden = json.loads((ROOT / "data" / "golden_vectors" / "imd_1948se_longitudes.json").read_text(encoding="utf-8"))

    t0_jd = gregorian_to_jd(2026, 3, 21.0)
    t1_jd = gregorian_to_jd(2027, 3, 23.0)

    def _swe_roots(sid_mode: int, kind: str) -> list[float]:
        swe.set_sid_mode(sid_mode)
        grid = np.linspace(t0_jd, t1_jd, 368 * 16 + 1)

        def val(jd_ut: float) -> float:
            jd_tt = jd_ut + 69.25 / 86400.0
            st = swe.calc(jd_tt, swe.SUN, swe.FLG_SWIEPH)[0][0]
            mt = swe.calc(jd_tt, swe.MOON, swe.FLG_SWIEPH)[0][0]
            aya = swe.get_ayanamsa(jd_tt)
            if kind == "tithi":
                return (mt - st) % 360.0
            if kind == "nak":
                return (mt - aya) % 360.0
            return (mt + st - 2.0 * aya) % 360.0

        step = 12.0 if kind == "tithi" else 360.0 / 27.0
        u = np.rad2deg(np.unwrap(np.deg2rad([val(float(t)) for t in grid])))
        roots: list[float] = []
        for k in range(int(math.floor(u[0] / step)), int(math.ceil(u[-1] / step)) + 1):
            tgt = k * step
            diff = u - tgt
            idx = np.where((diff[:-1] <= 0) & (diff[1:] > 0))[0]
            if len(idx):
                i = int(idx[0])
                roots.append(float(brentq(lambda t: wrap_180(val(t) - (tgt % 360.0)), float(grid[i]), float(grid[i + 1]), xtol=1e-9)))
        return sorted(roots)

    def _lon_stats(sid_mode: int) -> dict[str, Any]:
        swe.set_sid_mode(sid_mode)
        s_errs, m_errs, aya_diffs = [], [], []
        for r in lons_golden:
            y, m, d = map(int, r["gregorian_date"].split("-"))
            jd = gregorian_to_jd(y, m, float(d))
            aya = swe.get_ayanamsa(jd)
            st = swe.calc(jd, swe.SUN, swe.FLG_SWIEPH)[0][0]
            mt = swe.calc(jd, swe.MOON, swe.FLG_SWIEPH)[0][0]
            st_de = de440.compute_state(imd_prof, jd, scale="TT")
            aya_diffs.append((aya - st_de.ayanamsa_deg) * 3600.0)
            s_errs.append(wrap_180(wrap_360(st - aya) - float(r["sun_nirayana_deg"])) * 3600.0)
            m_errs.append(wrap_180(wrap_360(mt - aya) - float(r["moon_nirayana_deg"])) * 3600.0)
        return {
            "ayanamsa_minus_imd_eq5_mean_arcsec": float(np.mean(aya_diffs)),
            "sun_1arcsec_signed_mean_arcsec": float(np.mean(s_errs)),
            "sun_1arcsec_mae_arcsec": float(np.mean(np.abs(s_errs))),
            "moon_1arcsec_signed_mean_arcsec": float(np.mean(m_errs)),
            "moon_1arcsec_mae_arcsec": float(np.mean(np.abs(m_errs))),
        }

    ae_t = sorted(e.jd_ut for e in find_tithi_boundaries(ae, imd_prof, t0_jd, t1_jd))
    ae_n = sorted(e.jd_ut for e in find_nakshatra_boundaries(ae, imd_prof, t0_jd, t1_jd))
    ae_y = sorted(e.jd_ut for e in find_yoga_boundaries(ae, imd_prof, t0_jd, t1_jd))

    summary = {
        "pyswisseph_version": getattr(swe, "__version__", "2.10.3.2"),
        "swisseph_se_sidm_lahiri": {
            "proxy_for": ["ext_vedicdatetime", "ext_drik_panchanga", "ext_jyotisha"],
            "longitudes_0h_tt": _lon_stats(swe.SIDM_LAHIRI),
            "tithi_events": _eval_event_metrics(_swe_roots(swe.SIDM_LAHIRI, "tithi"), daily_golden, "tithi_raw"),
            "nakshatra_events": _eval_event_metrics(_swe_roots(swe.SIDM_LAHIRI, "nak"), daily_golden, "nakshatra_raw"),
            "yoga_events": _eval_event_metrics(_swe_roots(swe.SIDM_LAHIRI, "yoga"), daily_golden, "yoga_raw"),
        },
        "swisseph_se_sidm_true_citra": {
            "longitudes_0h_tt": _lon_stats(swe.SIDM_TRUE_CITRA),
        },
        "astronomy_engine_aligned_vsop_ile54": {
            "proxy_for": ["ext_surendrajat_panchang"],
            "tithi_events": _eval_event_metrics(ae_t, daily_golden, "tithi_raw"),
            "nakshatra_events": _eval_event_metrics(ae_n, daily_golden, "nakshatra_raw"),
            "yoga_events": _eval_event_metrics(ae_y, daily_golden, "yoga_raw"),
        },
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Saved external baselines summary to {OUT_PATH}")


if __name__ == "__main__":
    main()
