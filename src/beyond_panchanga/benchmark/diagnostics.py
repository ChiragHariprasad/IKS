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
        "corr_midpoint_residual_vs_12h_eot_change": corr_eot,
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
    """Audit AE Espenak-Meeus DeltaT range and 5-term _iau2000b vs Skyfield 77-term IAU2000B (F06/F14)."""
    from astronomy import astronomy as ae_mod
    from skyfield.nutationlib import iau2000b_radians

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
