"""Benchmark external Panchanga software proxies (SwissEph SE_SIDM_LAHIRI/TRUE_CITRA/Eq.(5)-aligned, Astronomy Engine,
and live third-party tools surendrajat/panchang & webresh/drik-panchanga) against IMD 1948 SE.

Run via: `uv run --with pyswisseph python scripts/benchmark_external_baselines.py`
to keep GPL/AGPL Swiss Ephemeris strictly outside pyproject.toml / uv.lock runtime dependencies.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
import swisseph as swe
from scipy.optimize import brentq

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.coordinates.sidereal import ayanamsa_deg
from beyond_panchanga.events import find_nakshatra_boundaries, find_tithi_boundaries, find_yoga_boundaries
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time import gregorian_to_jd, jd_to_datetime_utc, wrap_180, wrap_360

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


def _eval_sunrise_metrics(errs_s: list[float]) -> dict[str, Any]:
    a = np.asarray(errs_s, dtype=float)
    return {
        "n_events": int(len(a)),
        "signed_mean_s": float(np.mean(a)),
        "sd_s": float(np.std(a, ddof=1)),
        "mae_s": float(np.mean(np.abs(a))),
        "max_abs_s": float(np.max(np.abs(a))),
        "n_exceed_30s": int(np.sum(np.abs(a) > 30.0)),
    }


def _eval_surendrajat_json(json_path: Path, daily_golden: list[dict[str, Any]]) -> dict[str, Any]:
    rows = json.loads(json_path.read_text(encoding="utf-8"))
    def _ms_to_jd(ms: float) -> float:
        return float(ms) / 86400000.0 + 2440587.5
    sr_errs: list[float] = []
    t_jds: list[float] = []
    n_jds: list[float] = []
    y_jds: list[float] = []
    for r_ext, r_imd in zip(rows, daily_golden):
        yy, mm, dd = map(int, r_imd["gregorian_date"].split("-"))
        jd0 = gregorian_to_jd(yy, mm, float(dd)) - 5.5 / 24.0
        if r_ext.get("sunrise_utc_ms") and r_imd.get("sunrise_ist_hours") is not None:
            tgt = jd0 + float(r_imd["sunrise_ist_hours"]) / 24.0
            sr_errs.append((_ms_to_jd(r_ext["sunrise_utc_ms"]) - tgt) * 86400.0)
        if r_ext.get("tithi_end_utc_ms"):
            t_jds.append(_ms_to_jd(r_ext["tithi_end_utc_ms"]))
        if r_ext.get("nak_end_utc_ms"):
            n_jds.append(_ms_to_jd(r_ext["nak_end_utc_ms"]))
        if r_ext.get("yoga_end_utc_ms"):
            y_jds.append(_ms_to_jd(r_ext["yoga_end_utc_ms"]))
    return {
        "repo": "surendrajat/panchang",
        "commit": "3945f838",
        "runtime": "Node v22.22.2 + astronomy-engine@2.1.19 (IAU-2006 mean Lahiri without nutation; -50 arcmin sunrise)",
        "unmodified_run_ok": True,
        "sunrise_events_50arcmin_vs_47": _eval_sunrise_metrics(sr_errs),
        "tithi_events": _eval_event_metrics(sorted(t_jds), daily_golden, "tithi_raw"),
        "nakshatra_events": _eval_event_metrics(sorted(n_jds), daily_golden, "nakshatra_raw"),
        "yoga_events": _eval_event_metrics(sorted(y_jds), daily_golden, "yoga_raw"),
    }


def _eval_drik_panchanga(repo_dir: Path, daily_golden: list[dict[str, Any]]) -> dict[str, Any]:
    sys.path.insert(0, str(repo_dir))
    import panchanga as dp  # type: ignore[import-not-found]
    place = dp.Place(23.0 + 11.0 / 60.0, 82.5, 5.5)
    unmodified_error = ""
    try:
        dp.sunrise(dp.gregorian_to_jd(dp.Date(2026, 3, 22)), place)
    except Exception as exc:
        unmodified_error = f"{type(exc).__name__}: {exc}"

    orig_rt, orig_cu = swe.rise_trans, swe.calc_ut
    swe.rise_trans = (
        lambda tjdut, body, lon, lat, rsmi=0, *a, **kw: orig_rt(tjdut, body, rsmi=rsmi, geopos=(lon, lat, 0.0))
        if not isinstance(lon, (tuple, list))
        else orig_rt(tjdut, body, lon, lat, rsmi, *a, **kw)
    )
    swe.calc_ut = lambda jd, body, flag=0, **kw: orig_cu(jd, body, kw.pop("flag", flag))[0]
    try:
        sr_errs: list[float] = []
        t_jds: list[float] = []
        n_jds: list[float] = []
        y_jds: list[float] = []
        def _hms(v: list[float]) -> float:
            return float(v[0]) + float(v[1]) / 60.0 + float(v[2]) / 3600.0
        for r_imd in daily_golden:
            yy, mm, dd = map(int, r_imd["gregorian_date"].split("-"))
            jd_0h_ut = dp.gregorian_to_jd(dp.Date(yy, mm, dd))
            jd0_ist = gregorian_to_jd(yy, mm, float(dd)) - 5.5 / 24.0
            sr_hms = dp.sunrise(jd_0h_ut, place)[1]
            if r_imd.get("sunrise_ist_hours") is not None:
                sr_errs.append((_hms(sr_hms) - float(r_imd["sunrise_ist_hours"])) * 3600.0)
            t_jds.append(jd0_ist + _hms(dp.tithi(jd_0h_ut, place)[1]) / 24.0)
            n_jds.append(jd0_ist + _hms(dp.nakshatra(jd_0h_ut, place)[1]) / 24.0)
            y_jds.append(jd0_ist + _hms(dp.yoga(jd_0h_ut, place)[1]) / 24.0)
    finally:
        swe.rise_trans = orig_rt
        swe.calc_ut = orig_cu

    return {
        "repo": "webresh/drik-panchanga",
        "commit": "325c7f37",
        "runtime": f"Python 3.12 + pyswisseph {getattr(swe, '__version__', '2.10.3.2')}",
        "unmodified_run_ok": False,
        "unmodified_failure": unmodified_error,
        "shimmed_api_notes": "Thin wrapper restoring legacy swe.rise_trans/calc_ut signatures; unmodified code also fails on swe.calc_ut(flag=...) kwarg and 6-tuple indexing.",
        "sunrise_events_bit_disc_center_vs_47": _eval_sunrise_metrics(sr_errs),
        "tithi_events": _eval_event_metrics(sorted(t_jds), daily_golden, "tithi_raw"),
        "nakshatra_events": _eval_event_metrics(sorted(n_jds), daily_golden, "nakshatra_raw"),
        "yoga_events": _eval_event_metrics(sorted(y_jds), daily_golden, "yoga_raw"),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Benchmark external Panchanga backends and actual upstream tools.")
    ap.add_argument("--surendrajat-json", type=Path, default=None, help="Optional raw 365-day output from Node runner.")
    ap.add_argument("--drik-panchanga-dir", type=Path, default=None, help="Optional path to cloned webresh/drik-panchanga repo.")
    args = ap.parse_args()

    reg = ProfileRegistry(ROOT / "data" / "profiles")
    imd_prof = reg.get("imd_pac_variable_ayanamsa_de440_v1")
    ae = get_engine("astronomy_engine_vsop", ROOT)
    de440 = get_engine("skyfield_de440s", ROOT)
    daily_golden = json.loads((ROOT / "data" / "golden_vectors" / "imd_1948se_daily.json").read_text(encoding="utf-8"))
    lons_golden = json.loads((ROOT / "data" / "golden_vectors" / "imd_1948se_longitudes.json").read_text(encoding="utf-8"))

    t0_jd = gregorian_to_jd(2026, 3, 21.0)
    t1_jd = gregorian_to_jd(2027, 3, 23.0)

    def _swe_roots(sid_mode: int | None, kind: str) -> list[float]:
        if sid_mode is not None:
            swe.set_sid_mode(sid_mode)
        grid = np.linspace(t0_jd, t1_jd, 368 * 16 + 1)

        def val(jd_ut: float) -> float:
            # Map UT/UTC benchmark coordinate cleanly via pinned EOP ΔT in Skyfield timescale
            jd_tt = float(de440.ts.from_datetime(jd_to_datetime_utc(jd_ut)).tt)
            st = swe.calc(jd_tt, swe.SUN, swe.FLG_SWIEPH)[0][0]
            mt = swe.calc(jd_tt, swe.MOON, swe.FLG_SWIEPH)[0][0]
            aya = ayanamsa_deg(imd_prof, jd_tt, scale="TT") if sid_mode is None else swe.get_ayanamsa(jd_tt)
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
                roots.append(float(brentq(lambda t, _tgt=tgt: wrap_180(val(t) - (_tgt % 360.0)), float(grid[i]), float(grid[i + 1]), xtol=1e-9)))
        return sorted(roots)

    def _lon_stats(sid_mode: int | None) -> dict[str, Any]:
        if sid_mode is not None:
            swe.set_sid_mode(sid_mode)
        s_errs, m_errs, aya_diffs = [], [], []
        for r in lons_golden:
            y, m, d = map(int, r["gregorian_date"].split("-"))
            jd = gregorian_to_jd(y, m, float(d))
            aya = ayanamsa_deg(imd_prof, jd, scale="TT") if sid_mode is None else swe.get_ayanamsa(jd)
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

    _, _rf = swe.calc(t0_jd, swe.MOON, swe.FLG_SWIEPH)
    ephem_flag = "FLG_MOSEPH_fallback_no_se1" if (_rf & swe.FLG_MOSEPH) else "FLG_SWIEPH_se1"

    prev = json.loads(OUT_PATH.read_text(encoding="utf-8")) if OUT_PATH.exists() else {}
    summary: dict[str, Any] = {
        "pyswisseph_version": getattr(swe, "__version__", "2.10.3.2"),
        "pyswisseph_ephemeris_flag": ephem_flag,
        "swisseph_se_sidm_lahiri": {
            "proxy_for": ["ext_vedicdatetime", "ext_drik_panchanga", "ext_jyotisha"],
            "ephemeris_backend": ephem_flag,
            "longitudes_0h_tt": _lon_stats(swe.SIDM_LAHIRI),
            "tithi_events": _eval_event_metrics(_swe_roots(swe.SIDM_LAHIRI, "tithi"), daily_golden, "tithi_raw"),
            "nakshatra_events": _eval_event_metrics(_swe_roots(swe.SIDM_LAHIRI, "nak"), daily_golden, "nakshatra_raw"),
            "yoga_events": _eval_event_metrics(_swe_roots(swe.SIDM_LAHIRI, "yoga"), daily_golden, "yoga_raw"),
        },
        "swisseph_eq5_aligned": {
            "description": f"Fair convention-aligned SwissEph ({ephem_flag}) using identical Eq.(5) variable ayanamsa and EOP ΔT",
            "ephemeris_backend": ephem_flag,
            "longitudes_0h_tt": _lon_stats(None),
            "tithi_events": _eval_event_metrics(_swe_roots(None, "tithi"), daily_golden, "tithi_raw"),
            "nakshatra_events": _eval_event_metrics(_swe_roots(None, "nak"), daily_golden, "nakshatra_raw"),
            "yoga_events": _eval_event_metrics(_swe_roots(None, "yoga"), daily_golden, "yoga_raw"),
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
    if args.surendrajat_json is not None:
        summary["surendrajat_panchang_actual"] = _eval_surendrajat_json(args.surendrajat_json, daily_golden)
    elif "surendrajat_panchang_actual" in prev:
        summary["surendrajat_panchang_actual"] = prev["surendrajat_panchang_actual"]

    if args.drik_panchanga_dir is not None:
        summary["webresh_drik_panchanga_actual"] = _eval_drik_panchanga(args.drik_panchanga_dir, daily_golden)
    elif "webresh_drik_panchanga_actual" in prev:
        summary["webresh_drik_panchanga_actual"] = prev["webresh_drik_panchanga_actual"]

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Saved external baselines summary to {OUT_PATH}")


if __name__ == "__main__":
    main()
