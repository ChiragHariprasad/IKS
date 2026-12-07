"""Statistical, chronological, ingress-baseline, and Horizons-subset diagnostics for E1/E2."""
from __future__ import annotations

import math
import re
from datetime import date, timedelta
from typing import Any, Callable

import astronomy
import numpy as np
from scipy.optimize import brentq
from scipy.stats import kstest

from beyond_panchanga.coordinates.sidereal import (
    CHITRAPAKSA_J2000_BASELINE_DEG,
    IMD_REF_AYANAMSA_DEG,
    IMD_REF_JD,
    J2000_JD,
    ayanamsa_deg,
    iau_nutation_dpsi_deg,
    lieske1977_general_precession_deg,
)
from beyond_panchanga.time import gregorian_to_jd, wrap_180
from beyond_panchanga.time.scales import jd_to_datetime_utc

IMD_MEAN_REF_AYANAMSA_DEG = 24.0 + 13.0 / 60.0 + 24.0 / 3600.0
SAHA_1956_JD_TT = 2435553.5  # 1956-03-21 00:00 TT
SAHA_1956_AYANAMSA_DEG = 23.0 + 15.0 / 60.0


def parse_all_hm(tok: str) -> list[float]:
    """Extract all decimal IST hour stamps (e.g., double-ending days) from an IMD cell."""
    out: list[float] = []
    for m in re.finditer(r"(\d{1,2})\s*[-:]\s*(\d{2})", tok):
        out.append(int(m.group(1)) + int(m.group(2)) / 60.0)
    return out


def compute_residual_report(
    signed_errors_s: list[float] | np.ndarray,
    bootstrap_fn: Callable[..., tuple[float, float, float]],
    *,
    quantization_half_width_s: float = 30.0,
) -> dict[str, Any]:
    """Summarize signed residuals with bootstrap CI, quantization tests, and >30 s diagnostics."""
    arr = np.asarray(signed_errors_s, dtype=float)
    arr = arr[~np.isnan(arr)]
    n = int(len(arr))
    if n == 0:
        return {"n": 0}
    abs_arr = np.abs(arr)
    signed_mean, sm_lo, sm_hi = bootstrap_fn(arr, np.mean)
    mae, mae_lo, mae_hi = bootstrap_fn(abs_arr, np.mean)
    sd_s = float(np.std(arr, ddof=1)) if n > 1 else 0.0
    excess_mae = max(0.0, mae - 0.5 * quantization_half_width_s)
    implied_bias = math.sqrt(2.0 * quantization_half_width_s * excess_mae)
    ks_shape_p = float(
        kstest(arr - np.mean(arr), "uniform", args=(-quantization_half_width_s, 2.0 * quantization_half_width_s)).pvalue
    )
    ks_full_p = float(
        kstest(arr, "uniform", args=(-quantization_half_width_s, 2.0 * quantization_half_width_s)).pvalue
    )
    n_exceed = int(np.sum(abs_arr > quantization_half_width_s))
    return {
        "n": n,
        "signed_mean_s": signed_mean,
        "signed_mean_ci95": [sm_lo, sm_hi],
        "sd_s": sd_s,
        "mae_s": mae,
        "mae_ci95": [mae_lo, mae_hi],
        "median_abs_s": float(np.median(abs_arr)),
        "p95_abs_s": float(np.percentile(abs_arr, 95)),
        "max_abs_s": float(np.max(abs_arr)),
        "implied_constant_bias_if_uniform_s": implied_bias,
        "n_exceed_30s": n_exceed,
        "frac_exceed_30s": float(n_exceed / n),
        "ks_shape_p": ks_shape_p,
        "ks_full_p": ks_full_p,
    }


def analyze_sunrise_sunset_systematics(
    de440: Any,
    imd_prof: Any,
    central_loc: Any,
    daily_golden: list[dict[str, Any]],
    sunrise_err_s: list[float | None],
    find_sunrise_sunset_fn: Any,
) -> dict[str, Any]:
    """Analyze sunrise/sunset solar-longitude harmonics and 12 h declination/EoT signatures (F03)."""
    lam_deg, err_sr, err_ss, dur_half_h, mid_h, d_decl, d_eot_s = [], [], [], [], [], [], []
    prev_eot_min: float | None = None
    for i, rec in enumerate(daily_golden):
        y, m, d = map(int, rec["gregorian_date"].split("-"))
        jd_0h_ist = gregorian_to_jd(y, m, float(d)) - 5.5 / 24.0
        rise_ev, set_ev = find_sunrise_sunset_fn(de440, imd_prof, y, m, d, central_loc)
        rise_h = (rise_ev.jd_ut - jd_0h_ist) * 24.0
        set_h = (set_ev.jd_ut - jd_0h_ist) * 24.0 if set_ev is not None else rise_h + 12.0
        ss_err = (set_h - rec["sunset_ist_hours"]) * 3600.0 if rec.get("sunset_ist_hours") is not None else None
        sr_err = sunrise_err_s[i]

        # Solar declination & EoT change from Skyfield apparent Sun across sunrise->sunset (~12 h)
        t_r = de440.ts.from_datetime(jd_to_datetime_utc(rise_ev.jd_ut))
        t_s = de440.ts.from_datetime(jd_to_datetime_utc(set_ev.jd_ut))
        _, dec_r, _ = de440.earth.at(t_r).observe(de440.sun).apparent().radec()
        _, dec_s, _ = de440.earth.at(t_s).observe(de440.sun).apparent().radec()
        sd_state = de440.compute_state(imd_prof, jd_0h_ist + 0.25, scale="UT")

        half_dur_diff_s = None
        if rec.get("sunrise_ist_hours") is not None and rec.get("sunset_ist_hours") is not None:
            half_dur_pub = (rec["sunset_ist_hours"] - rec["sunrise_ist_hours"]) / 2.0
            half_dur_pred = (set_h - rise_h) / 2.0
            half_dur_diff_s = (half_dur_pred - half_dur_pub) * 3600.0

        # Equation of time proxy from apparent solar RA across +/- 6 h around local noon
        jd_noon = jd_0h_ist + 0.5 - central_loc.longitude_deg / 360.0 + 5.5 / 24.0
        t_n0 = de440.ts.from_datetime(jd_to_datetime_utc(jd_noon - 0.25))
        t_n1 = de440.ts.from_datetime(jd_to_datetime_utc(jd_noon + 0.25))
        ra0, _, _ = de440.earth.at(t_n0).observe(de440.sun).apparent().radec()
        ra1, _, _ = de440.earth.at(t_n1).observe(de440.sun).apparent().radec()
        dra_deg = ((ra1.hours * 15.0 - ra0.hours * 15.0 + 180.0) % 360.0) - 180.0
        mean_motion_deg_12h = 360.0 / 365.24219878 * 0.5
        eot_change_min = (mean_motion_deg_12h - dra_deg) * 4.0

        if sr_err is not None and ss_err is not None and half_dur_diff_s is not None:
            lam_deg.append(sd_state.sun_tropical_lon_deg)
            err_sr.append(sr_err)
            err_ss.append(ss_err)
            dur_half_h.append(half_dur_diff_s)
            mid_h.append(0.5 * (sr_err + ss_err))
            d_decl.append(float(dec_s.degrees - dec_r.degrees))
            d_eot_s.append(float(eot_change_min))

    lam_rad = np.deg2rad(np.asarray(lam_deg))
    y_sr = np.asarray(err_sr)
    X = np.column_stack([np.ones_like(lam_rad), np.sin(lam_rad), np.cos(lam_rad), np.sin(2 * lam_rad), np.cos(2 * lam_rad)])
    beta, _, _, _ = np.linalg.lstsq(X, y_sr, rcond=None)
    resid_sr = y_sr - X @ beta
    corr_decl = float(np.corrcoef(np.asarray(dur_half_h), np.asarray(d_decl))[0, 1]) if len(dur_half_h) > 2 else 0.0
    corr_eot = float(np.corrcoef(np.asarray(mid_h), np.asarray(d_eot_s))[0, 1]) if len(mid_h) > 2 else 0.0
    slope_decl = float(np.polyfit(np.asarray(d_decl), np.asarray(dur_half_h), 1)[0]) if len(dur_half_h) > 2 else 0.0
    slope_eot = float(np.polyfit(np.asarray(d_eot_s), np.asarray(mid_h), 1)[0]) if len(mid_h) > 2 else 0.0
    return {
        "harmonic_coefficients_s": [float(v) for v in beta],
        "harmonic_labels": ["const", "sin_lam", "cos_lam", "sin_2lam", "cos_2lam"],
        "sunrise_raw_sd_s": float(np.std(y_sr, ddof=1)),
        "sunrise_raw_mae_s": float(np.mean(np.abs(y_sr))),
        "sunrise_raw_n_exceed_30s": int(np.sum(np.abs(y_sr) > 30.0)),
        "sunrise_harmonic_resid_sd_s": float(np.std(resid_sr, ddof=1)),
        "sunrise_harmonic_resid_mae_s": float(np.mean(np.abs(resid_sr))),
        "sunrise_harmonic_resid_n_exceed_30s": int(np.sum(np.abs(resid_sr) > 30.0)),
        "sunset_signed_mean_s": float(np.mean(err_ss)),
        "sunset_sd_s": float(np.std(err_ss, ddof=1)),
        "sunset_mae_s": float(np.mean(np.abs(err_ss))),
        "sunset_n_exceed_30s": int(np.sum(np.abs(err_ss) > 30.0)),
        "corr_half_duration_residual_vs_12h_decl_change": corr_decl,
        "half_duration_slope_s_per_deg": slope_decl,
        "corr_midpoint_residual_vs_12h_eot_change": corr_eot,
        "midpoint_slope_s_per_min": slope_eot,
    }


def evaluate_event_matching_sweep(
    daily_golden: list[dict[str, Any]],
    solved_events: dict[str, list[Any]],
    tolerances_days: tuple[float, ...] = (0.005, 0.01, 0.02, 0.05, 0.1, 0.2),
) -> dict[str, Any]:
    """Evaluate 1-to-1 event matching across tolerance windows including double-ending days (F08)."""
    field_map = {"tithi": "tithi_raw", "nakshatra": "nakshatra_raw", "yoga": "yoga_raw"}
    table_jds: dict[str, list[float]] = {k: [] for k in field_map}
    for rec in daily_golden:
        y, m, d = map(int, rec["gregorian_date"].split("-"))
        jd_0h_ist = gregorian_to_jd(y, m, float(d)) - 5.5 / 24.0
        for ek, fk in field_map.items():
            for h in parse_all_hm(rec[fk]):
                table_jds[ek].append(jd_0h_ist + h / 24.0)

    sweep_out: dict[str, Any] = {}
    for ek, pub_list in table_jds.items():
        pub_sorted = sorted(pub_list)
        min_pub = pub_sorted[0] - 0.05
        max_pub = pub_sorted[-1] + 0.05
        pred_in_span = sorted(e.jd_ut for e in solved_events[ek] if min_pub <= e.jd_ut <= max_pub)

        per_w: list[dict[str, Any]] = []
        errs_by_w: dict[float, list[float]] = {}
        for w in tolerances_days:
            used_pred: set[int] = set()
            matched_errs: list[float] = []
            for t_pub in pub_sorted:
                cand = [
                    (idx, t_p)
                    for idx, t_p in enumerate(pred_in_span)
                    if idx not in used_pred and abs(t_p - t_pub) <= w
                ]
                if cand:
                    best_i, best_tp = min(cand, key=lambda pair: abs(pair[1] - t_pub))
                    used_pred.add(best_i)
                    matched_errs.append((best_tp - t_pub) * 86400.0)
            n_tab = len(pub_sorted)
            n_pred = len(pred_in_span)
            n_match = len(matched_errs)
            errs_by_w[w] = matched_errs
            per_w.append(
                {
                    "w_days": float(w),
                    "w_minutes": float(w * 1440.0),
                    "table_events": n_tab,
                    "predicted_events_in_span": n_pred,
                    "matched_events": n_match,
                    "unmatched_table": n_tab - n_match,
                    "unmatched_predicted": n_pred - n_match,
                    "mae_s": float(np.mean(np.abs(matched_errs))) if matched_errs else 0.0,
                    "max_abs_s": float(np.max(np.abs(matched_errs))) if matched_errs else 0.0,
                }
            )
        sweep_out[ek] = {
            "table_events_total": len(pub_sorted),
            "predicted_events_in_span": len(pred_in_span),
            "sweep": per_w,
        }
    return sweep_out


def evaluate_ingress_baselines(
    de440: Any,
    imd_prof: Any,
    transits_golden: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compare 13 IMD solar transits against Eq. (5) and ayanamsa baselines (F04)."""
    p_ref = lieske1977_general_precession_deg(IMD_REF_JD)
    p_1956 = lieske1977_general_precession_deg(SAHA_1956_JD_TT)
    n_ref = iau_nutation_dpsi_deg(IMD_REF_JD)

    def _aya_eq5(jd_ut: float) -> float:
        return ayanamsa_deg(imd_prof, jd_ut, scale="UT")

    def _aya_mean_24_13_24(jd_ut: float) -> float:
        jd_tt = jd_ut + 69.184 / 86400.0
        return IMD_MEAN_REF_AYANAMSA_DEG + (lieske1977_general_precession_deg(jd_tt) - p_ref)

    def _aya_lieske_from_true(jd_ut: float) -> float:
        jd_tt = jd_ut + 69.184 / 86400.0
        return IMD_REF_AYANAMSA_DEG + (lieske1977_general_precession_deg(jd_tt) - p_ref)

    def _aya_saha_1956(jd_ut: float) -> float:
        jd_tt = jd_ut + 69.184 / 86400.0
        return SAHA_1956_AYANAMSA_DEG + (lieske1977_general_precession_deg(jd_tt) - p_1956)

    def _aya_linear_j2000(jd_ut: float) -> float:
        jd_tt = jd_ut + 69.184 / 86400.0
        return CHITRAPAKSA_J2000_BASELINE_DEG + 50.290966 * ((jd_tt - J2000_JD) / 365.25) / 3600.0

    def _aya_frozen(jd_ut: float) -> float:
        return IMD_REF_AYANAMSA_DEG + 0.0 * n_ref

    models: list[tuple[str, str, Callable[[float], float]]] = [
        ("imd_variable_eq5", "Anchored variable Eq. (5) [24°13'30'' + ΔP + ΔΔψ]", _aya_eq5),
        ("mean_anchored_24_13_24", "Mean anchored [24°13'24'' + ΔP, no nutation]", _aya_mean_24_13_24),
        ("lieske_from_24_13_30", "Lieske precession [24°13'30'' + ΔP, no nutation]", _aya_lieske_from_true),
        ("saha_1956_lieske_mean", "CRC/Saha 1956 + Lieske mean [no nutation]", _aya_saha_1956),
        ("linear_chitrapaksa_j2000", "Linear Chitrapakṣa (J2000 50.291''/yr)", _aya_linear_j2000),
        ("frozen_24_13_30", "Frozen Chaitra 1 anchor (24°13'30'' const.)", _aya_frozen),
    ]

    results: list[dict[str, Any]] = []
    for key, label, aya_fn in models:
        signed_s: list[float] = []
        implied_dA_as: list[float] = []
        for tr in transits_golden:
            y, m, d = map(int, tr["gregorian_date"].split("-"))
            tgt_jd = gregorian_to_jd(y, m, float(d)) - 5.5 / 24.0 + tr["ist_hours"] / 24.0
            lon_target = float(tr["target_sidereal_lon_deg"])

            def _fn(t: float) -> float:
                sun_trop, _ = de440._raw_ecliptic_lons(t, scale="UT")
                return float(wrap_180((sun_trop - aya_fn(t)) - lon_target))

            root = float(brentq(_fn, tgt_jd - 0.5, tgt_jd + 0.5, xtol=1e-9, rtol=1e-13, maxiter=100))
            err_sec = (root - tgt_jd) * 86400.0
            signed_s.append(err_sec)
            eps_d = 1e-3
            v_deg_per_day = (_fn(root + eps_d) - _fn(root - eps_d)) / (2.0 * eps_d)
            v_deg_per_s = v_deg_per_day / 86400.0
            implied_dA_as.append(-v_deg_per_s * err_sec * 3600.0)

        arr = np.asarray(signed_s, dtype=float)
        da_arr = np.asarray(implied_dA_as, dtype=float)
        n = len(arr)
        results.append(
            {
                "model_id": key,
                "label": label,
                "n_transits": n,
                "mae_s": float(np.mean(np.abs(arr))),
                "bias_s": float(np.mean(arr)),
                "sd_s": float(np.std(arr, ddof=1)) if n > 1 else 0.0,
                "max_abs_s": float(np.max(np.abs(arr))),
                "implied_ayanamsa_offset_arcsec": float(np.mean(da_arr)),
                "implied_ayanamsa_se_arcsec": float(np.std(da_arr, ddof=1) / math.sqrt(n)) if n > 1 else 0.0,
            }
        )
    return {
        "n_transits": len(transits_golden),
        "models": results,
    }


def evaluate_four_way_timestamp_test(
    de440: Any,
    imd_prof: Any,
    lons_golden: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Test 00:00 TT vs 05:29 IST vs 05:30 IST (UTC) vs 00:00 UT1 on 365 daily longitudes (F07)."""
    hypotheses = ("00:00 TT", "05:29:00 IST", "05:30:00 IST (00:00 UTC)", "00:00 UT1")
    sun_errs: dict[str, list[float]] = {h: [] for h in hypotheses}
    moon_errs: dict[str, list[float]] = {h: [] for h in hypotheses}

    for lr in lons_golden:
        y, m, d = map(int, lr["gregorian_date"].split("-"))
        jd_0h = gregorian_to_jd(y, m, float(d))
        sun_tab = float(lr["sun_nirayana_deg"])
        moon_tab = float(lr["moon_nirayana_deg"])

        # 1. 00:00 TT
        st_tt = de440.compute_state(imd_prof, jd_0h, scale="TT")
        # 2. 05:29:00 IST (= 23:59 UTC prev day)
        st_529 = de440.compute_state(imd_prof, jd_0h - 1.0 / 1440.0, scale="UT")
        # 3. 05:30:00 IST (= 00:00 UTC)
        st_530 = de440.compute_state(imd_prof, jd_0h, scale="UT")
        # 4. 00:00 UT1 converted directly via Skyfield timescale (which uses pinned finals2000A DUT1)
        jd_ut1_as_tt = float(de440.ts.ut1_jd(jd_0h).tt)
        st_ut1 = de440.compute_state(imd_prof, jd_ut1_as_tt, scale="TT")

        for label, st in (
            ("00:00 TT", st_tt),
            ("05:29:00 IST", st_529),
            ("05:30:00 IST (00:00 UTC)", st_530),
            ("00:00 UT1", st_ut1),
        ):
            sun_errs[label].append(float(wrap_180(st.sun_sidereal_lon_deg - sun_tab)) * 3600.0)
            moon_errs[label].append(float(wrap_180(st.moon_sidereal_lon_deg - moon_tab)) * 3600.0)

    out: list[dict[str, Any]] = []
    for label in hypotheses:
        se = np.asarray(sun_errs[label], dtype=float)
        me = np.asarray(moon_errs[label], dtype=float)
        out.append(
            {
                "hypothesis": label,
                "n_epochs": len(se),
                "sun_mae_arcsec": float(np.mean(np.abs(se))),
                "sun_max_arcsec": float(np.max(np.abs(se))),
                "moon_mae_arcsec": float(np.mean(np.abs(me))),
                "moon_bias_arcsec": float(np.mean(me)),
                "moon_max_arcsec": float(np.max(np.abs(me))),
            }
        )
    return out


def classify_horizons_subsets(
    de440: Any,
    vsop: Any,
    say_prof: Any,
    hor_epochs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Break down DE441 Horizons comparison into measured, predicted, and beyond-EOP subsets (F02)."""
    # eop.261202.p270228 bounds (MJD TT): measured <= 2026-12-02 (61376), predicted <= 2027-02-27 (61463)
    subsets: dict[str, dict[str, list[float]]] = {
        "measured": {"de_s": [], "de_m": [], "ae_s": [], "ae_m": []},
        "predicted": {"de_s": [], "de_m": [], "ae_s": [], "ae_m": []},
        "held_out_beyond_eop": {"de_s": [], "de_m": [], "ae_s": [], "ae_m": []},
    }
    for he in hor_epochs:
        jd_tt = float(he["jd_tt"])
        mjd = jd_tt - 2400000.5
        if mjd <= 61376.0 + 1e-6:
            bucket = "measured"
        elif mjd <= 61463.0 + 1e-6:
            bucket = "predicted"
        else:
            bucket = "held_out_beyond_eop"
        sd = de440.compute_state(say_prof, jd_tt, scale="TT")
        sv = vsop.compute_state(say_prof, jd_tt, scale="TT")
        subsets[bucket]["de_s"].append(abs(float(wrap_180(sd.sun_tropical_lon_deg - he["sun_ecl_lon_deg"]))) * 3600.0)
        subsets[bucket]["de_m"].append(abs(float(wrap_180(sd.moon_tropical_lon_deg - he["moon_ecl_lon_deg"]))) * 3600.0)
        subsets[bucket]["ae_s"].append(abs(float(wrap_180(sv.sun_tropical_lon_deg - he["sun_ecl_lon_deg"]))) * 3600.0)
        subsets[bucket]["ae_m"].append(abs(float(wrap_180(sv.moon_tropical_lon_deg - he["moon_ecl_lon_deg"]))) * 3600.0)

    def _stats(vals: list[float]) -> dict[str, float]:
        arr = np.asarray(vals, dtype=float)
        if len(arr) == 0:
            return {"mae": 0.0, "p95": 0.0, "max": 0.0}
        return {
            "mae": float(np.mean(arr)),
            "p95": float(np.percentile(arr, 95)),
            "max": float(np.max(arr)),
        }

    out: dict[str, Any] = {}
    for bucket, d in subsets.items():
        out[bucket] = {
            "n_epochs": len(d["de_s"]),
            "de440s_sun_arcsec": _stats(d["de_s"]),
            "de440s_moon_arcsec": _stats(d["de_m"]),
            "ae_sun_arcsec": _stats(d["ae_s"]),
            "ae_moon_arcsec": _stats(d["ae_m"]),
        }
    return out


def audit_astronomy_engine_internals(de440: Any) -> dict[str, Any]:
    """Audit AE Espenak-Meeus DeltaT, 5-term _iau2000b, package version/SHA-256, and Skyfield nutation API (F06/N12)."""
    import hashlib
    import importlib.metadata
    import inspect
    from pathlib import Path
    from astronomy import astronomy as ae_mod
    from skyfield.nutationlib import iau2000b_radians
    from skyfield.timelib import Time

    ae_file = Path(ae_mod.__file__).resolve()
    ae_sha256 = hashlib.sha256(ae_file.read_bytes()).hexdigest()
    try:
        ae_ver = importlib.metadata.version("astronomy-engine")
    except Exception:
        ae_ver = "unknown"
    try:
        sf_ver = importlib.metadata.version("skyfield")
    except Exception:
        sf_ver = "unknown"
    sf_nut_src = inspect.getsource(Time._nutation_angles_radians.method)
    sf_active_fn = "iau2000a_radians" if "iau2000a_radians" in sf_nut_src else "unknown"

    start_d = date(2026, 3, 22)
    jds_tt = []
    ae_dts = []
    ae_dpsi_as = []
    for k in range(365):
        d = start_d + timedelta(days=k)
        jd_tt = gregorian_to_jd(d.year, d.month, float(d.day))
        jds_tt.append(jd_tt)
        t_ae = astronomy.Time.Make(d.year, d.month, d.day, 0, 0, 0.0)
        ae_dts.append(float(ae_mod.DeltaT_EspenakMeeus(t_ae.ut)))
        ae_dpsi_as.append(float(ae_mod._iau2000b(t_ae).dpsi))

    sf_dpsi_as = np.rad2deg(iau2000b_radians(de440.ts.tt_jd(np.asarray(jds_tt)))[0]) * 3600.0
    ae_nut_diff = np.abs(np.asarray(ae_dpsi_as) - sf_dpsi_as)
    return {
        "astronomy_engine_version": ae_ver,
        "astronomy_py_sha256": ae_sha256,
        "skyfield_version": sf_ver,
        "skyfield_active_nutation_fn": sf_active_fn,
        "skyfield_table6_benchmark_fn": "iau2000b_radians",
        "delta_t_model": "Espenak-Meeus polynomial (2005<=y<2050 in astronomy.py:L248-250)",
        "ae_delta_t_min_s": float(min(ae_dts)),
        "ae_delta_t_max_s": float(max(ae_dts)),
        "nutation_model": "5-term truncated _iau2000b in astronomy.py:L1055-1092",
        "ae_5term_vs_sf_77term_dpsi_arcsec": {
            "n_epochs": 365,
            "mae": float(np.mean(ae_nut_diff)),
            "p95": float(np.percentile(ae_nut_diff, 95)),
            "max": float(np.max(ae_nut_diff)),
        },
    }


def diagnose_yoga_residuals(
    de440: Any,
    imd_prof: Any,
    daily_golden: list[dict[str, Any]],
    lons_golden: list[dict[str, Any]],
    yoga_evs: list[Any],
) -> dict[str, Any]:
    """Diagnose the -4.03 s Yoga mean bias via IMD's own 1\" longitude spline & alternative ayanamsas (N1)."""
    from scipy.interpolate import CubicSpline

    jds_0h_tt = np.array([gregorian_to_jd(*map(int, r["gregorian_date"].split("-"))) for r in lons_golden], dtype=float)
    cs_sun = CubicSpline(jds_0h_tt, np.rad2deg(np.unwrap(np.deg2rad([float(r["sun_nirayana_deg"]) for r in lons_golden]))))
    cs_moon = CubicSpline(jds_0h_tt, np.rad2deg(np.unwrap(np.deg2rad([float(r["moon_nirayana_deg"]) for r in lons_golden]))))
    tt_grid = np.linspace(jds_0h_tt[0], jds_0h_tt[-1], 365 * 48 + 1)
    y_span = 360.0 / 27.0
    raw_u = cs_sun(tt_grid) + cs_moon(tt_grid)
    spline_utc: list[float] = []
    for k in range(int(math.floor(raw_u[0] / y_span)), int(math.ceil(raw_u[-1] / y_span)) + 1):
        tgt = k * y_span
        diff = raw_u - tgt
        idx = np.where((diff[:-1] <= 0) & (diff[1:] > 0))[0]
        if len(idx):
            i = int(idx[0])
            rtt = brentq(lambda t: float(cs_sun(t) + cs_moon(t) - tgt), tt_grid[i], tt_grid[i + 1], xtol=1e-9)
            spline_utc.append(float(de440.ts.tt_jd(rtt).utc_datetime().timestamp() / 86400.0 + 2440587.5))

    pub_all: list[float] = []
    day_hrs: list[tuple[float, float]] = []
    for rec in daily_golden:
        y, m, d = map(int, rec["gregorian_date"].split("-"))
        jd0 = gregorian_to_jd(y, m, float(d)) - 5.5 / 24.0
        for h in parse_all_hm(rec["yoga_raw"]):
            pub_all.append(jd0 + h / 24.0)
            day_hrs.append((h, jd0 + h / 24.0))
    pub_all.sort()

    def _match_arr(preds: list[float]) -> tuple[np.ndarray, float]:
        used: set[int] = set()
        errs: list[float] = []
        for tp in pub_all:
            cand = [(i, p) for i, p in enumerate(preds) if i not in used and abs(p - tp) < 0.08]
            if cand:
                bi, bp = min(cand, key=lambda x: abs(x[1] - tp))
                used.add(bi)
                errs.append((bp - tp) * 86400.0)
        arr = np.asarray(errs, dtype=float)
        return arr, float(np.std(arr, ddof=1) / math.sqrt(len(arr))) if len(arr) > 1 else 0.0

    pred_eq5 = sorted(e.jd_ut for e in yoga_evs)
    arr_sp, se_sp = _match_arr(spline_utc)
    arr_de, se_de = _match_arr(pred_eq5)

    # DE440s Eq.(5) minus IMD 1"-table spline Yoga
    de_vs_sp: list[float] = []
    for tp in spline_utc:
        cand = [p for p in pred_eq5 if abs(p - tp) < 0.05]
        if cand:
            bp = min(cand, key=lambda p: abs(p - tp))
            de_vs_sp.append((bp - tp) * 86400.0)

    # Diurnal (<18h vs >=18h IST) check on matched DE440s Yoga residuals
    used_d: set[int] = set()
    errs_day, errs_night = [], []
    for h, tp in sorted(day_hrs, key=lambda x: x[1]):
        cand = [(i, p) for i, p in enumerate(pred_eq5) if i not in used_d and abs(p - tp) < 0.05]
        if cand:
            bi, bp = min(cand, key=lambda x: abs(x[1] - tp))
            used_d.add(bi)
            (errs_day if h < 18.0 else errs_night).append((bp - tp) * 86400.0)

    # Alternate ayanamsa checks specifically on Yoga
    p_ref = lieske1977_general_precession_deg(IMD_REF_JD)
    t_aya_grid = np.linspace(jds_0h_tt[0] - 1.0, jds_0h_tt[-1] + 1.0, 367 * 16 + 1)
    trop_sum_grid = []
    for t in t_aya_grid:
        st, mt = de440._raw_ecliptic_lons(float(t), scale="UT")
        trop_sum_grid.append(st + mt)
    trop_u = np.rad2deg(np.unwrap(np.deg2rad([v % 360.0 for v in trop_sum_grid])))

    def _alt_yoga(aya_fn: Callable[[float], float]) -> dict[str, Any]:
        y_u = trop_u - np.array([2.0 * aya_fn(float(t)) for t in t_aya_grid])
        def _raw_y(t: float) -> float:
            st, mt = de440._raw_ecliptic_lons(float(t), scale="UT")
            return (st + mt - 2.0 * aya_fn(float(t))) % 360.0
        roots = []
        for k in range(int(math.floor(y_u[0] / y_span)), int(math.ceil(y_u[-1] / y_span)) + 1):
            tgt_u = k * y_span
            diff = y_u - tgt_u
            idx = np.where((diff[:-1] <= 0) & (diff[1:] > 0))[0]
            if len(idx):
                i = int(idx[0])
                tgt_m = tgt_u % 360.0
                roots.append(float(brentq(lambda t: float(wrap_180(_raw_y(t) - tgt_m)), float(t_aya_grid[i]), float(t_aya_grid[i + 1]), xtol=1e-9)))
        a, se = _match_arr(sorted(roots))
        return {"n": int(len(a)), "mean_s": float(np.mean(a)), "se_s": se, "sd_s": float(np.std(a, ddof=1)), "n_exceed_30s": int(np.sum(np.abs(a) > 30.0))}

    alt_models = {
        "mean_24_13_24_plus_dP_no_nut": _alt_yoga(lambda t: IMD_MEAN_REF_AYANAMSA_DEG + (lieske1977_general_precession_deg(t + 69.184 / 86400.0) - p_ref)),
        "true_24_13_30_plus_dP_no_nut": _alt_yoga(lambda t: IMD_REF_AYANAMSA_DEG + (lieske1977_general_precession_deg(t + 69.184 / 86400.0) - p_ref)),
        "fixed_24_13_30": _alt_yoga(lambda t: IMD_REF_AYANAMSA_DEG),
        "fixed_24_13_24": _alt_yoga(lambda t: IMD_MEAN_REF_AYANAMSA_DEG),
        "eq5_plus_1_10arcsec": _alt_yoga(lambda t: ayanamsa_deg(imd_prof, t, scale="UT") + 1.10 / 3600.0),
    }
    return {
        "imd_1arcsec_spline_vs_printed_yoga": {"n": int(len(arr_sp)), "mean_s": float(np.mean(arr_sp)), "se_s": se_sp, "sd_s": float(np.std(arr_sp, ddof=1)), "n_exceed_30s": int(np.sum(np.abs(arr_sp) > 30.0))},
        "de440s_eq5_all_transitions": {"n": int(len(arr_de)), "mean_s": float(np.mean(arr_de)), "se_s": se_de, "sd_s": float(np.std(arr_de, ddof=1)), "n_exceed_30s": int(np.sum(np.abs(arr_de) > 30.0))},
        "de440s_minus_imd_spline_yoga_s": {"mean_s": float(np.mean(de_vs_sp)), "sd_s": float(np.std(de_vs_sp, ddof=1)), "max_s": float(np.max(np.abs(de_vs_sp)))},
        "diurnal_mean_s": {"day_lt_18h": float(np.mean(errs_day)), "night_ge_18h": float(np.mean(errs_night))},
        "alternative_ayanamsa_hypotheses": alt_models,
    }


def diagnose_daily_longitudes(
    root: Any,
    de440: Any,
    imd_prof: Any,
    lons_golden: list[dict[str, Any]],
    hor_epochs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute signed residuals, re-anchoring test (v3 2.3), and Saka 1947/1948 0.0001\" validation."""
    import json
    from pathlib import Path

    de_s, de_m, hor_s, hor_m = [], [], [], []
    for lr, hr in zip(lons_golden, hor_epochs):
        y, m, d = map(int, lr["gregorian_date"].split("-"))
        jd = gregorian_to_jd(y, m, float(d))
        sd = de440.compute_state(imd_prof, jd, scale="TT")
        aya = sd.ayanamsa_deg
        s_tab = float(lr["sun_nirayana_deg"])
        m_tab = float(lr["moon_nirayana_deg"])
        de_s.append(float(wrap_180(sd.sun_sidereal_lon_deg - s_tab)) * 3600.0)
        de_m.append(float(wrap_180(sd.moon_sidereal_lon_deg - m_tab)) * 3600.0)
        hor_s.append(float(wrap_180((float(hr["sun_ecl_lon_deg"]) - aya) - s_tab)) * 3600.0)
        hor_m.append(float(wrap_180((float(hr["moon_ecl_lon_deg"]) - aya) - m_tab)) * 3600.0)

    doy = np.arange(len(de_s), dtype=float)
    X = np.column_stack([np.ones_like(doy), np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25), np.sin(4 * np.pi * doy / 365.25), np.cos(4 * np.pi * doy / 365.25)])

    def _stats(vals: list[float]) -> dict[str, Any]:
        arr = np.asarray(vals, dtype=float)
        beta = np.linalg.lstsq(X, arr, rcond=None)[0]
        return {
            "n": int(len(arr)),
            "signed_mean_arcsec": float(np.mean(arr)),
            "se_arcsec": float(np.std(arr, ddof=1) / math.sqrt(len(arr))),
            "sd_arcsec": float(np.std(arr, ddof=1)),
            "mae_arcsec": float(np.mean(np.abs(arr))),
            "max_abs_arcsec": float(np.max(np.abs(arr))),
            "n_exceed_0_5_arcsec": int(np.sum(np.abs(arr) > 0.5)),
            "frac_exceed_0_5_arcsec": float(np.mean(np.abs(arr) > 0.5)),
            "harmonic_resid_sd_arcsec": float(np.std(arr - X @ beta, ddof=1)),
        }

    # Test Fix Plan v3 Sec 2.3: re-anchor on Sun alone (within +-0.5" print rounding of 24d13'30")
    dA_1as = float(np.mean(de_s))
    sun_re_1as = np.asarray(de_s) - dA_1as
    moon_re_1as = np.asarray(de_m) - dA_1as

    # Out-of-sample Saka 1947 (n=83) & Saka 1948 (n=296) against official 0.0001" IMD nirlon PDFs
    # Note: official IMD nlongitude.htm serves a rolling archive (2025-12-29 .. 2027-01-11; 69 late-Saka-1948 days unpublished).
    oos_summary: dict[str, Any] = {}
    oos_path = Path(root) / "data" / "golden_vectors" / "imd_1947_1948_out_of_sample.json"
    if oos_path.exists():
        from skyfield.nutationlib import iau2000a_radians
        from beyond_panchanga.coordinates.sidereal import iau_nutation_dpsi_deg

        oos = json.loads(oos_path.read_text(encoding="utf-8"))
        nirl = oos.get("nirlon_daily_0h_tt", [])
        nref_14 = iau_nutation_dpsi_deg(IMD_REF_JD)
        nref_2a = float(iau2000a_radians(de440.ts.tt_jd(IMD_REF_JD))[0]) * 180.0 / math.pi
        pre_s, pre_m, in_s, in_m = [], [], [], []
        pre_s_2a, pre_m_2a, in_s_2a, in_m_2a = [], [], [], []
        for rec in nirl:
            y, m, d = map(int, rec["gregorian_date"].split("-"))
            jd = gregorian_to_jd(y, m, float(d))
            st = de440.compute_state(imd_prof, jd, scale="TT")
            rs = float(wrap_180(st.sun_sidereal_lon_deg - rec["sun_nirayana_deg"])) * 3600.0
            rm = float(wrap_180(st.moon_sidereal_lon_deg - rec["moon_nirayana_deg"])) * 3600.0
            nut2a_deg = float(iau2000a_radians(de440.ts.tt_jd(jd))[0]) * 180.0 / math.pi
            dn_diff_as = ((nut2a_deg - nref_2a) - (iau_nutation_dpsi_deg(jd) - nref_14)) * 3600.0
            rs_2a = rs - dn_diff_as
            rm_2a = rm - dn_diff_as
            if rec["saka_year"] == 1947:
                pre_s.append(rs)
                pre_m.append(rm)
                pre_s_2a.append(rs_2a)
                pre_m_2a.append(rm_2a)
            else:
                in_s.append(rs)
                in_m.append(rm)
                in_s_2a.append(rs_2a)
                in_m_2a.append(rm_2a)
        def _sub_stat(v: list[float]) -> dict[str, Any]:
            a = np.asarray(v, dtype=float)
            sd = float(np.std(a, ddof=1)) if len(a) > 1 else 0.0
            return {
                "n": int(len(a)),
                "mean_arcsec": float(np.mean(a)),
                "se_arcsec": float(sd / math.sqrt(len(a))) if len(a) else 0.0,
                "sd_arcsec": sd,
                "mae_arcsec": float(np.mean(np.abs(a))),
                "max_abs_arcsec": float(np.max(np.abs(a))),
            }
        dA_nirl = float(np.mean(in_s)) if in_s else 0.0
        st47_m14 = _sub_stat(pre_m)
        st48_m14 = _sub_stat(in_m)
        st47_m2a = _sub_stat(pre_m_2a)
        st48_m2a = _sub_stat(in_m_2a)
        oos_summary = {
            "precision_arcsec": oos.get("nirlon_precision_arcsec", 0.0001),
            "window_note": "Official IMD nlongitude.htm serves 2025-12-29..2027-01-11 (69 late-Saka-1948 days unpublished).",
            "pre_anchor_saka1947_sun": _sub_stat(pre_s),
            "pre_anchor_saka1947_moon": st47_m14,
            "in_sample_saka1948_sun": _sub_stat(in_s),
            "in_sample_saka1948_moon": st48_m14,
            "pre_anchor_saka1947_sun_iau2000a": _sub_stat(pre_s_2a),
            "pre_anchor_saka1947_moon_iau2000a": st47_m2a,
            "in_sample_saka1948_sun_iau2000a": _sub_stat(in_s_2a),
            "in_sample_saka1948_moon_iau2000a": st48_m2a,
            "moon_inter_year_shift_14term_arcsec": float(st48_m14["mean_arcsec"] - st47_m14["mean_arcsec"]),
            "moon_inter_year_shift_iau2000a_arcsec": float(st48_m2a["mean_arcsec"] - st47_m2a["mean_arcsec"]),
            "sun_reanchor_delta_arcsec": dA_nirl,
            "moon_resid_after_sun_reanchor_arcsec": float(np.mean(np.asarray(in_m) - dA_nirl)) if in_m else 0.0,
        }

    return {
        "de440s_minus_imd_sun": _stats(de_s),
        "de440s_minus_imd_moon": _stats(de_m),
        "horizons_de441_minus_imd_sun": _stats(hor_s),
        "horizons_de441_minus_imd_moon": _stats(hor_m),
        "reanchor_1arcsec_sun_delta_arcsec": dA_1as,
        "reanchor_1arcsec_sun_resid_mae": float(np.mean(np.abs(sun_re_1as))),
        "reanchor_1arcsec_moon_resid_mean": float(np.mean(moon_re_1as)),
        "reanchor_1arcsec_moon_resid_mae": float(np.mean(np.abs(moon_re_1as))),
        "nirlon_0_0001arcsec_saka1947_1948": oos_summary,
    }


def _fit_uniform_normal_nll(r: np.ndarray, half_width: float = 30.0, n_bootstrap: int = 2000) -> dict[str, Any]:
    """Fit Uniform[-H, +H] + Normal(b, sigma) NLL, parametric bootstrap LRT, H-edge sensitivity, & binomial tail test."""
    from scipy import optimize, special, stats

    ndtr = special.ndtr

    def _fit_single(arr: np.ndarray, hw: float) -> tuple[float, float, float, float, float]:
        inv2h = 1.0 / (2.0 * hw)

        def _nll(theta: list[float] | np.ndarray) -> float:
            b, log_s = float(theta[0]), float(theta[1])
            s = math.exp(max(-10.0, min(6.0, log_s)))
            invs = 1.0 / s
            p = (ndtr((arr - b + hw) * invs) - ndtr((arr - b - hw) * invs)) * inv2h
            return float(-np.log(np.maximum(p, 1e-300)).sum())

        res = optimize.minimize(_nll, [float(np.mean(arr)), math.log(max(1.0, float(np.std(arr)) * 0.25))], method="Nelder-Mead")
        b_hat = float(res.x[0])
        s_hat = float(math.exp(max(-10.0, min(6.0, float(res.x[1])))))
        res0 = optimize.minimize(lambda t: _nll([0.0, float(t[0])]), [math.log(max(1.0, s_hat))], method="Nelder-Mead")
        s0_hat = float(math.exp(max(-10.0, min(6.0, float(res0.x[0])))))
        lr = max(0.0, 2.0 * (float(res0.fun) - float(res.fun)))
        return b_hat, s_hat, s0_hat, lr, float(res.fun)

    b_hat, s_hat, s0_hat, lr_obs, nll_mle = _fit_single(r, half_width)

    # Parametric bootstrap under H0: Uniform[-H, +H] + Normal(0, s0_hat) to bypass sharp-edge/boundary regularity loss
    rng = np.random.default_rng(20260401 + len(r))
    boot_mat = rng.uniform(-half_width, half_width, size=(n_bootstrap, len(r))) + rng.normal(0.0, s0_hat, size=(n_bootstrap, len(r)))
    inv2h = 1.0 / (2.0 * half_width)
    log_s0 = math.log(max(1e-4, s0_hat))
    ge_count = 0
    for i in range(n_bootstrap):
        ri = boot_mat[i]
        def _nll_b(theta: list[float] | np.ndarray, _ri: np.ndarray = ri) -> float:
            b, ls = float(theta[0]), float(theta[1])
            s = math.exp(max(-10.0, min(6.0, ls)))
            invs = 1.0 / s
            p = (ndtr((_ri - b + half_width) * invs) - ndtr((_ri - b - half_width) * invs)) * inv2h
            return float(-np.log(np.maximum(p, 1e-300)).sum())
        r1 = optimize.minimize(_nll_b, [float(np.mean(ri)), log_s0], method="Nelder-Mead", options={"maxiter": 80})
        r0 = optimize.minimize(lambda t, _fn=_nll_b: _fn([0.0, float(t[0])]), [log_s0], method="Nelder-Mead", options={"maxiter": 50})
        if 2.0 * (float(r0.fun) - float(r1.fun)) >= lr_obs:
            ge_count += 1
    p_boot = float((1 + ge_count) / (1 + n_bootstrap))

    # Box half-width sensitivity across H in {29.5, 30.0, 30.5}
    hw_sens = {}
    for hw in (29.5, 30.0, 30.5):
        bh, sh, _, lrh, _ = _fit_single(r, hw)
        hw_sens[f"H_{hw:.1f}"] = {
            "shift_s": bh,
            "jitter_sd_s": sh,
            "lrt_chi2_1df": lrh,
            "p_chi2": float(stats.chi2.sf(lrh, 1)),
        }

    # Model-free exact two-sided binomial sign test on residuals exceeding ±half_width
    neg_gt = int(np.sum(r < -half_width))
    pos_gt = int(np.sum(r > half_width))
    tot_gt = neg_gt + pos_gt
    binom_p = float(stats.binomtest(neg_gt, tot_gt, 0.5).pvalue) if tot_gt > 0 else 1.0

    return {
        "n": int(len(r)),
        "shift_s": b_hat,
        "jitter_sd_s": s_hat,
        "null_jitter_sd_s": s0_hat,
        "nll_mle": nll_mle,
        "lrt_chi2_1df": lr_obs,
        "p_shift": float(stats.chi2.sf(lr_obs, 1)),
        "p_shift_boot": p_boot,
        "n_bootstrap": int(n_bootstrap),
        "half_width_sensitivity": hw_sens,
        "neg_exceed_half_width": neg_gt,
        "pos_exceed_half_width": pos_gt,
        "binomial_tail_p": binom_p,
        "expected_exceedances_from_shift_alone": abs(float(np.mean(r))) / (2.0 * half_width) * len(r),
        "observed_exceedances_gt_30s": tot_gt,
    }


def analyze_sunrise_hypotheses_and_metros(
    root: Any,
    de440: Any,
    daily_golden: list[dict[str, Any]],
    central: Any,
) -> dict[str, Any]:
    """Test 8 sunrise hypotheses (incl. +5.5h IST-as-UT solar ephemeris scan, v3 2.2), 4-metro tables.html, and SMRS 1947/48 PDFs."""
    import json
    from pathlib import Path
    from skyfield.api import wgs84

    sr_dates = []
    ss_dates = []
    for rec in daily_golden:
        y, m, d = map(int, rec["gregorian_date"].split("-"))
        jd0 = gregorian_to_jd(y, m, float(d)) - 5.5 / 24.0
        sr_dates.append((jd0, jd0 + rec["sunrise_ist_hours"] / 24.0))
        ss_dates.append((jd0, jd0 + rec["sunset_ist_hours"] / 24.0))

    R_SUN_KM = 696340.0
    topo0 = de440.earth + wgs84.latlon(central.latitude_deg, central.longitude_deg, elevation_m=0.0)

    def _run_topo(topo_obj: Any, dip_fn: Callable[..., float], dates_list: list[tuple[float, float]]) -> dict[str, Any]:
        errs = []
        for _, tp in dates_list:
            def _f(t: float) -> float:
                obs = topo_obj.at(de440.ts.from_datetime(jd_to_datetime_utc(t))).observe(de440.sun).apparent()
                alt, _, dist = obs.altaz()
                return float(alt.degrees - dip_fn(dist))
            r = float(brentq(_f, tp - 0.02, tp + 0.02, xtol=1e-9))
            errs.append((r - tp) * 86400.0)
        a = np.asarray(errs, dtype=float)
        nll = _fit_uniform_normal_nll(a)
        return {"mean_s": float(np.mean(a)), "sd_s": float(np.std(a, ddof=1)), "mae_s": float(np.mean(np.abs(a))), "max_s": float(np.max(np.abs(a))), "n_exceed_30s": int(np.sum(np.abs(a) > 30.0)), "jitter_sd_s": nll["jitter_sd_s"]}

    phi = math.radians(central.latitude_deg)
    lon_e = central.longitude_deg
    h0 = math.radians(-47.0 / 60.0)
    f_wgs = 1.0 / 298.257223563
    lat_gc = math.degrees(math.atan((1.0 - f_wgs) ** 2 * math.tan(phi)))
    topo_gc = de440.earth + wgs84.latlon(lat_gc, lon_e, elevation_m=0.0)
    topo_300m = de440.earth + wgs84.latlon(central.latitude_deg, lon_e, elevation_m=300.0)
    dip_300m_deg = -(47.0 + 1.76 * math.sqrt(300.0) / 60.0) / 60.0

    # Closed-form 12:00 IST reference & +5.5h IST-as-UT solar ephemeris shift (decl & EoT evaluated at t_event + 5.5h IST)
    cf_12_sr, dh55_sr, dh55_ss = [], [], []
    for (jd0, tp_sr), (_, tp_ss) in zip(sr_dates, ss_dates):
        tsf = de440.ts.from_datetime(jd_to_datetime_utc(jd0 + 0.5))
        ra, dec, _ = de440.earth.at(tsf).observe(de440.sun).apparent().radec(epoch="date")
        lha = ((float(tsf.gast) * 15.0 + lon_e - float(ra.hours) * 15.0 + 180.0) % 360.0) - 180.0
        jd_n = (jd0 + 0.5) - lha / 360.0
        cosH = (math.sin(h0) - math.sin(phi) * math.sin(math.radians(float(dec.degrees)))) / (math.cos(phi) * math.cos(math.radians(float(dec.degrees))))
        cf_12_sr.append(((jd_n - math.degrees(math.acos(cosH)) / 360.0) - tp_sr) * 86400.0)

        for is_sr, tp_ev, out_l in [(True, tp_sr, dh55_sr), (False, tp_ss, dh55_ss)]:
            jd_eph = tp_ev + 5.5 / 24.0
            ts_eph = de440.ts.from_datetime(jd_to_datetime_utc(jd_eph))
            ra_e, dec_e, _ = de440.earth.at(ts_eph).observe(de440.sun).apparent().radec(epoch="date")
            lha_e = ((float(ts_eph.gast) * 15.0 + lon_e - float(ra_e.hours) * 15.0 + 180.0) % 360.0) - 180.0
            jn_e = jd_eph - lha_e / 360.0
            jn_e -= round(jn_e - (jd0 + 0.5))
            cH_e = (math.sin(h0) - math.sin(phi) * math.sin(math.radians(float(dec_e.degrees)))) / (math.cos(phi) * math.cos(math.radians(float(dec_e.degrees))))
            H_e = math.degrees(math.acos(cH_e)) / 360.0
            pred_e = (jn_e - H_e) if is_sr else (jn_e + H_e)
            out_l.append((pred_e - tp_ev) * 86400.0)

    def _arr_stat(v: list[float]) -> dict[str, Any]:
        a = np.asarray(v, dtype=float)
        nll = _fit_uniform_normal_nll(a)
        return {"mean_s": float(np.mean(a)), "sd_s": float(np.std(a, ddof=1)), "mae_s": float(np.mean(np.abs(a))), "max_s": float(np.max(np.abs(a))), "n_exceed_30s": int(np.sum(np.abs(a) > 30.0)), "jitter_sd_s": nll["jitter_sd_s"], "min_s": float(np.min(a)), "raw_max_s": float(np.max(a))}

    hyps = {
        "baseline_fixed_47am": _run_topo(topo0, lambda dist: -47.0 / 60.0, sr_dates),
        "variable_solar_semidiameter": _run_topo(topo0, lambda dist: -(31.0 / 60.0 + math.degrees(math.asin(R_SUN_KM / dist.km))), sr_dates),
        "refraction_30am_plus_16am": _run_topo(topo0, lambda dist: -46.0 / 60.0, sr_dates),
        "refraction_34am_plus_16am": _run_topo(topo0, lambda dist: -50.0 / 60.0, sr_dates),
        "geocentric_latitude": _run_topo(topo_gc, lambda dist: -47.0 / 60.0, sr_dates),
        "elevation_300m_dip": _run_topo(topo_300m, lambda dist: dip_300m_deg, sr_dates),
        "closed_form_noon_12h_ist": _arr_stat(cf_12_sr),
        "dh_plus_5_5h_ist_as_ut_sr": _arr_stat(dh55_sr),
        "dh_plus_5_5h_ist_as_ut_ss": _arr_stat(dh55_ss),
    }

    # Parse 4-metro tables.html (-47' vs -50') using exact IMD observatory coordinates printed in SMRS PDFs
    metro_results: dict[str, Any] = {}
    tbl_path = Path(root) / "data" / "external_manifests" / "imd_1948se_raw" / "tables.html"
    if tbl_path.exists():
        tbl = tbl_path.read_text(encoding="utf-8", errors="replace")
        clean_fn = lambda s: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)).strip()
        all_rows = []
        for tab in re.findall(r"<table[^>]*>(.*?)</table>", tbl, re.S | re.I):
            for r in re.findall(r"<tr[^>]*>(.*?)</tr>", tab, re.S | re.I):
                cols = [clean_fn(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S | re.I)]
                if len(cols) == 19 and cols[0].isdigit():
                    all_rows.append(cols)
        if len(all_rows) >= 365:
            start_d = date(2026, 3, 22)
            def _hm(tok: str) -> float:
                p = tok.split()
                return int(p[0]) + int(p[1]) / 60.0
            for cname, clat, clon, sr_c in [("Chennai", 13 + 4/60, 80 + 15/60, 3), ("Delhi", 28 + 39/60, 77 + 13/60, 7), ("Kolkata", 22.53, 88.33, 11), ("Mumbai", 18 + 58/60, 72 + 50/60, 15)]:
                tc = de440.earth + wgs84.latlon(clat, clon, elevation_m=0.0)
                metro_results[cname] = {}
                for dep_am in (47.0, 50.0):
                    esr = []
                    for k in range(365):
                        gd = start_d + timedelta(days=k)
                        jd0 = gregorian_to_jd(gd.year, gd.month, float(gd.day)) - 5.5 / 24.0
                        srp = jd0 + _hm(all_rows[k][sr_c]) / 24.0
                        r_sr = float(brentq(lambda t: float(tc.at(de440.ts.from_datetime(jd_to_datetime_utc(t))).observe(de440.sun).apparent().altaz()[0].degrees + dep_am / 60.0), srp - 0.02, srp + 0.02, xtol=1e-9))
                        esr.append((r_sr - srp) * 86400.0)
                    a = np.asarray(esr, dtype=float)
                    metro_results[cname][f"sr_{int(dep_am)}am"] = {"mean_s": float(np.mean(a)), "sd_s": float(np.std(a, ddof=1)), "n_exceed_30s": int(np.sum(np.abs(a) > 30.0))}

    # SMRS PDF pre-anchor Saka 1947 + Saka 1948 validation at printed SMRS coordinates (50') + seasonal analysis
    smrs_oos: dict[str, Any] = {}
    oos_path = Path(root) / "data" / "golden_vectors" / "imd_1947_1948_out_of_sample.json"
    if oos_path.exists():
        import datetime as _dt
        from scipy import stats as _stats

        smrs_map = json.loads(oos_path.read_text(encoding="utf-8")).get("smrs_stations", {})
        for cname, cdata in smrs_map.items():
            lat0, lon0 = float(cdata["printed_latitude_deg"]), float(cdata["printed_longitude_deg"])
            tc = de440.earth + wgs84.latlon(lat0, lon0, elevation_m=0.0)
            tc_p = de440.earth + wgs84.latlon(lat0 + 0.03, lon0 + 0.03, elevation_m=0.0)
            pre_e, in_e, all_e, all_doy, coord_e = [], [], [], [], []
            for row in cdata["rows"]:
                y, m, d = map(int, row["gregorian_date"].split("-"))
                jd0 = gregorian_to_jd(y, m, float(d)) - 5.5 / 24.0
                srp = jd0 + row["sunrise_ist_hours"] / 24.0
                r_sr = float(brentq(lambda t: float(tc.at(de440.ts.from_datetime(jd_to_datetime_utc(t))).observe(de440.sun).apparent().altaz()[0].degrees + 50.0 / 60.0), srp - 0.03, srp + 0.03, xtol=1e-9))
                r_p = float(brentq(lambda t: float(tc_p.at(de440.ts.from_datetime(jd_to_datetime_utc(t))).observe(de440.sun).apparent().altaz()[0].degrees + 50.0 / 60.0), srp - 0.03, srp + 0.03, xtol=1e-9))
                err = (r_sr - srp) * 86400.0
                (pre_e if row["saka_year"] == 1947 else in_e).append(err)
                all_e.append(err)
                coord_e.append((r_p - r_sr) * 86400.0)
                all_doy.append(_dt.date(y, m, d).timetuple().tm_yday)
            apre, ain = np.asarray(pre_e, dtype=float), np.asarray(in_e, dtype=float)
            aall, adoy = np.asarray(all_e, dtype=float), np.asarray(all_doy, dtype=float)
            acrd = np.asarray(coord_e, dtype=float)
            wz, wp = _stats.ttest_ind(apre, ain, equal_var=False)
            th = 2.0 * math.pi * adoy / 365.25
            X = np.column_stack([np.ones_like(th), np.cos(th), np.sin(th)])
            beta, *_ = np.linalg.lstsq(X, aall, rcond=None)
            beta_crd, *_ = np.linalg.lstsq(X, acrd, rcond=None)
            pred = X @ beta
            ss_tot = float(np.sum((aall - aall.mean()) ** 2))
            r2 = float(1.0 - np.sum((aall - pred) ** 2) / ss_tot) if ss_tot > 0 else 0.0
            smrs_oos[cname] = {
                "printed_lat_deg": cdata["printed_latitude_deg"],
                "printed_lon_deg": cdata["printed_longitude_deg"],
                "n_pre": int(len(apre)),
                "n_in": int(len(ain)),
                "pre_mean_s": float(np.mean(apre)),
                "pre_sd_s": float(np.std(apre, ddof=1)),
                "in_mean_s": float(np.mean(ain)),
                "in_sd_s": float(np.std(ain, ddof=1)),
                "pre_vs_in_welch_t": float(wz),
                "pre_vs_in_welch_p": float(wp),
                "annual_harmonic_amp_s": float(math.hypot(float(beta[1]), float(beta[2]))),
                "annual_harmonic_r2": r2,
                "coord_pert_0_03deg_mean_s": float(np.mean(acrd)),
                "coord_pert_0_03deg_seasonal_amp_s": float(math.hypot(float(beta_crd[1]), float(beta_crd[2]))),
            }

    return {"central_hypotheses": hyps, "metro_4cities_sunrise": metro_results, "smrs_out_of_sample_50am": smrs_oos}


def extract_lunar_outliers(
    de440: Any,
    daily_golden: list[dict[str, Any]],
    tithi_evs: list[Any],
    nak_evs: list[Any],
    yoga_evs: list[Any] | None = None,
    sunrise_errs_s: list[float] | None = None,
    sunset_errs_s: list[float] | None = None,
) -> dict[str, Any]:
    """Run NLL shift-jitter LRT + full-sample Spearman perigee test + list all >30 s outliers (v3 Sec 2.1)."""
    from scipy import stats

    outliers: list[dict[str, Any]] = []
    per_elem_all: dict[str, tuple[list[float], list[float]]] = {}
    for elem_key, ev_list, col_h in (("tithi", tithi_evs, "tithi_end_ist_hours"), ("nakshatra", nak_evs, "nakshatra_end_ist_hours")):
        evs = sorted(ev_list, key=lambda e: e.jd_ut)
        used: set[int] = set()
        errs_l: list[float] = []
        dist_l: list[float] = []
        for rec in daily_golden:
            th = rec.get(col_h)
            if th is None:
                continue
            y, m, d = map(int, rec["gregorian_date"].split("-"))
            jd0 = gregorian_to_jd(y, m, float(d)) - 5.5 / 24.0
            tgt = jd0 + th / 24.0
            cand = [(i, e) for i, e in enumerate(evs) if i not in used and abs(e.jd_ut - tgt) < 0.2]
            if not cand:
                continue
            bi, be = min(cand, key=lambda x: abs(x[1].jd_ut - tgt))
            used.add(bi)
            err_s = (be.jd_ut - tgt) * 86400.0
            tsf = de440.ts.from_datetime(jd_to_datetime_utc(be.jd_ut))
            _, _, dist = de440.earth.at(tsf).observe(de440.moon).apparent().radec()
            d_km = float(dist.km)
            errs_l.append(float(err_s))
            dist_l.append(d_km)
            if abs(err_s) > 30.0:
                sr_h = rec.get("sunrise_ist_hours") or 6.0
                outliers.append({
                    "date": rec["gregorian_date"],
                    "element": elem_key.capitalize(),
                    "residual_s": float(err_s),
                    "moon_dist_km": d_km,
                    "sunrise_margin_min": float((th - sr_h) * 60.0),
                })
        per_elem_all[elem_key] = (errs_l, dist_l)

    y_errs_l: list[float] = []
    if yoga_evs is not None:
        ye = sorted(yoga_evs, key=lambda e: e.jd_ut)
        used_y: set[int] = set()
        for rec in daily_golden:
            yh = rec.get("yoga_end_ist_hours")
            if yh is None:
                continue
            y, m, d = map(int, rec["gregorian_date"].split("-"))
            jd0 = gregorian_to_jd(y, m, float(d)) - 5.5 / 24.0
            tgt = jd0 + yh / 24.0
            cand = [(i, e) for i, e in enumerate(ye) if i not in used_y and abs(e.jd_ut - tgt) < 0.2]
            if cand:
                bi, be = min(cand, key=lambda x: abs(x[1].jd_ut - tgt))
                used_y.add(bi)
                y_errs_l.append(float((be.jd_ut - tgt) * 86400.0))

    nll_models = {
        "tithi": _fit_uniform_normal_nll(np.asarray(per_elem_all["tithi"][0], dtype=float)),
        "nakshatra": _fit_uniform_normal_nll(np.asarray(per_elem_all["nakshatra"][0], dtype=float)),
    }
    if y_errs_l:
        nll_models["yoga"] = _fit_uniform_normal_nll(np.asarray(y_errs_l, dtype=float))
    if sunrise_errs_s:
        nll_models["sunrise"] = _fit_uniform_normal_nll(np.asarray(sunrise_errs_s, dtype=float))
    if sunset_errs_s:
        nll_models["sunset"] = _fit_uniform_normal_nll(np.asarray(sunset_errs_s, dtype=float))

    def _perigee_stats(r_arr: np.ndarray, d_arr: np.ndarray) -> dict[str, Any]:
        sp_r = stats.spearmanr(d_arr, r_arr)
        sp_abs = stats.spearmanr(d_arr, np.abs(r_arr))
        q = np.digitize(d_arr, np.quantile(d_arr, [0.25, 0.5, 0.75]))

        def _fisher_ci_and_tost(rho: float, n_obs: int, delta: float = 0.10) -> dict[str, Any]:
            z = math.atanh(max(-0.9999, min(0.9999, rho)))
            se = 1.0 / math.sqrt(max(1, n_obs - 3))
            ci95 = [float(math.tanh(z - 1.959964 * se)), float(math.tanh(z + 1.959964 * se))]
            ci90 = [float(math.tanh(z - 1.644854 * se)), float(math.tanh(z + 1.644854 * se))]
            zd = math.atanh(delta)
            p_lo = float(stats.norm.sf((z + zd) / se))
            p_hi = float(stats.norm.cdf((z - zd) / se))
            return {"ci95": ci95, "ci90": ci90, "tost_delta_0_10_p": max(p_lo, p_hi)}

        f_signed = _fisher_ci_and_tost(float(sp_r.statistic), len(r_arr))
        f_abs = _fisher_ci_and_tost(float(sp_abs.statistic), len(r_arr))
        ols = stats.linregress(d_arr / 1.0e4, np.abs(r_arr))
        span_50k = float(ols.slope * 5.0)
        span_ci95 = [float((ols.slope - 1.959964 * ols.stderr) * 5.0), float((ols.slope + 1.959964 * ols.stderr) * 5.0)]
        return {
            "n": int(len(r_arr)),
            "spearman_dist_vs_signed_r": float(sp_r.statistic),
            "spearman_dist_vs_signed_p": float(sp_r.pvalue),
            "spearman_dist_vs_signed_ci95": f_signed["ci95"],
            "spearman_dist_vs_signed_tost_0_10_p": f_signed["tost_delta_0_10_p"],
            "spearman_dist_vs_abs_r": float(sp_abs.statistic),
            "spearman_dist_vs_abs_p": float(sp_abs.pvalue),
            "spearman_dist_vs_abs_ci95": f_abs["ci95"],
            "spearman_dist_vs_abs_ci90": f_abs["ci90"],
            "spearman_dist_vs_abs_tost_0_10_p": f_abs["tost_delta_0_10_p"],
            "abs_slope_s_per_10k_km": float(ols.slope),
            "abs_slope_se": float(ols.stderr),
            "perigee_apogee_50k_km_effect_s": span_50k,
            "perigee_apogee_50k_km_ci95_s": span_ci95,
            "quartile_gt30s_rates": [float((np.abs(r_arr[q == k]) > 30.0).mean()) for k in range(4)],
            "quartile_gt30s_counts": [int((np.abs(r_arr[q == k]) > 30.0).sum()) for k in range(4)],
        }

    rt, dt = np.asarray(per_elem_all["tithi"][0]), np.asarray(per_elem_all["tithi"][1])
    rn, dn = np.asarray(per_elem_all["nakshatra"][0]), np.asarray(per_elem_all["nakshatra"][1])
    perigee_tests = {
        "tithi": _perigee_stats(rt, dt),
        "nakshatra": _perigee_stats(rn, dn),
        "combined": _perigee_stats(np.concatenate([rt, rn]), np.concatenate([dt, dn])),
    }

    # Test for shared time-scale shift delta_t across elements (profile LRT + Welch contrasts)
    from scipy import optimize as _opt, special as _sp

    def _profile_shared_b(series_list: list[np.ndarray], hw: float = 30.0) -> tuple[float, float]:
        ndtr = _sp.ndtr
        inv2h = 1.0 / (2.0 * hw)

        def _series_min(b_val: float, arr: np.ndarray) -> float:
            def _nll_s(ls: np.ndarray) -> float:
                s = math.exp(max(-10.0, min(6.0, float(ls[0]))))
                invs = 1.0 / s
                p = (ndtr((arr - b_val + hw) * invs) - ndtr((arr - b_val - hw) * invs)) * inv2h
                return float(-np.log(np.maximum(p, 1e-300)).sum())
            r = _opt.minimize(_nll_s, [math.log(max(1.0, float(np.std(arr)) * 0.25))], method="Nelder-Mead")
            return float(r.fun)

        b_init = float(np.mean([float(np.mean(s)) for s in series_list]))
        res_shared = _opt.minimize(lambda x: sum(_series_min(float(x[0]), s) for s in series_list), [b_init], method="Nelder-Mead")
        return float(res_shared.x[0]), float(res_shared.fun)

    shared_timescale: dict[str, Any] = {}
    b_tn, nll_tn = _profile_shared_b([rt, rn])
    lr_tn = max(0.0, 2.0 * (nll_tn - (nll_models["tithi"]["nll_mle"] + nll_models["nakshatra"]["nll_mle"])))
    wt_tn = stats.ttest_ind(rt, rn, equal_var=False)
    shared_timescale["tithi_vs_nak"] = {
        "shared_shift_s": b_tn,
        "lr_df1": lr_tn,
        "p_chi2": float(stats.chi2.sf(lr_tn, 1)),
        "welch_diff_s": float(np.mean(rt) - np.mean(rn)),
        "welch_p": float(wt_tn.pvalue),
    }
    if y_errs_l:
        ry = np.asarray(y_errs_l, dtype=float)
        b_tny, nll_tny = _profile_shared_b([rt, rn, ry])
        lr_tny = max(0.0, 2.0 * (nll_tny - (nll_models["tithi"]["nll_mle"] + nll_models["nakshatra"]["nll_mle"] + nll_models["yoga"]["nll_mle"])))
        wt_yt = stats.ttest_ind(ry, rt, equal_var=False)
        wt_yn = stats.ttest_ind(ry, rn, equal_var=False)
        shared_timescale["tithi_nak_yoga"] = {
            "shared_shift_s": b_tny,
            "lr_df2": lr_tny,
            "p_chi2": float(stats.chi2.sf(lr_tny, 2)),
            "welch_yoga_minus_tithi_s": float(np.mean(ry) - np.mean(rt)),
            "welch_yoga_vs_tithi_p": float(wt_yt.pvalue),
            "welch_yoga_minus_nak_s": float(np.mean(ry) - np.mean(rn)),
            "welch_yoga_vs_nak_p": float(wt_yn.pvalue),
        }
        if sunrise_errs_s:
            rsr = np.asarray(sunrise_errs_s, dtype=float)
            b_all, nll_all = _profile_shared_b([rt, rn, ry, rsr])
            lr_all = max(0.0, 2.0 * (nll_all - (nll_models["tithi"]["nll_mle"] + nll_models["nakshatra"]["nll_mle"] + nll_models["yoga"]["nll_mle"] + nll_models["sunrise"]["nll_mle"])))
            shared_timescale["tithi_nak_yoga_sunrise"] = {
                "shared_shift_s": b_all,
                "lr_df3": lr_all,
                "p_chi2": float(stats.chi2.sf(lr_all, 3)),
            }

    outliers.sort(key=lambda r: (r["element"], r["date"]))
    nak_dates = [r["date"] for r in outliers if r["element"] == "Nakshatra"]
    tithi_dates = [r["date"] for r in outliers if r["element"] == "Tithi"]
    all_dist = np.concatenate([dt, dn])
    out_dist = np.asarray([r["moon_dist_km"] for r in outliers], dtype=float)
    return {
        "n_outliers": len(outliers),
        "mean_moon_dist_all_km": float(np.mean(all_dist)) if len(all_dist) else 0.0,
        "mean_moon_dist_outliers_km": float(np.mean(out_dist)) if len(out_dist) else 0.0,
        "exploratory_multiplicity_note": "Post-hoc diagnostic tests report unadjusted p-values with effect sizes/CIs and require exploratory interpretation.",
        "nll_shift_jitter_models": nll_models,
        "shared_timescale_tests": shared_timescale,
        "perigee_spearman_tests": perigee_tests,
        "nakshatra_outlier_dates_14": nak_dates,
        "tithi_outlier_dates_12": tithi_dates,
        "outliers": outliers,
    }


def ae_sun_horizon_regression(
    vsop: Any,
    say_prof: Any,
    hor_epochs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Fit annual solar harmonic on AE minus Horizons DE441 Sun residuals to check EOP confounding (N8)."""
    res = []
    for hr in hor_epochs:
        jd_tt = float(hr["jd_tt"])
        sv = vsop.compute_state(say_prof, jd_tt, scale="TT")
        res.append(float(wrap_180(sv.sun_tropical_lon_deg - float(hr["sun_ecl_lon_deg"]))) * 3600.0)
    y = np.asarray(res, dtype=float)
    doy = np.arange(len(y), dtype=float)
    X = np.column_stack([np.ones_like(doy), np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25)])
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    pred = X @ beta
    r2 = 1.0 - float(np.var(y - pred) / np.var(y)) if np.var(y) > 0 else 0.0
    return {
        "signed_mean_arcsec": float(np.mean(y)),
        "sd_arcsec": float(np.std(y, ddof=1)),
        "harmonic_coeffs_const_sin1y_cos1y": [float(v) for v in beta],
        "r_squared": r2,
        "subset_signed_means_arcsec": {
            "measured_0_256": float(np.mean(y[:256])),
            "predicted_256_343": float(np.mean(y[256:343])),
            "beyond_343_365": float(np.mean(y[343:])),
        },
    }
