"""Run the frozen modern profile on the held-out Saka 1946 almanac (research/heldout_saka1946_protocol.md)."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import ndtr

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.calendar.assignment import determine_lunar_month, LUNAR_MONTH_NAMES
from beyond_panchanga.coordinates.sidereal import ayanamsa_deg
from beyond_panchanga.events.solver import (
    _find_angular_crossings, find_conjunctions, find_local_sunrise_sunset, find_nakshatra_boundaries,
    find_solar_ingresses, find_tithi_boundaries, find_yoga_boundaries,
)
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time.scales import gregorian_to_jd, jd_to_datetime_utc, load_benchmark_locations, wrap_180

ROOT = Path(__file__).resolve().parents[1]
BLOCK, DRAWS, SEED = 28, 4000, 20261212
MATCH_DAYS = 0.005  # 7.2 minutes


def block_indices(n_days: int, rng: np.random.Generator) -> np.ndarray:
    starts = rng.integers(0, n_days, size=-(-n_days // BLOCK))
    return ((starts[:, None] + np.arange(BLOCK)) % n_days).ravel()[:n_days]


def block_ci(day_of: list[np.ndarray], stat, n_days: int, alphas=(0.05, 0.05 / 8)) -> dict:
    """Circular block bootstrap over civil days; `day_of` maps each series' values to its day index."""
    rng = np.random.default_rng(SEED)
    rows = [[np.flatnonzero(d == k) for k in range(n_days)] for d in day_of]
    draws = []
    for _ in range(DRAWS):
        days = block_indices(n_days, rng)
        draws.append(stat(*[np.concatenate([r[k] for k in days]).astype(int) for r in rows]))
    return {f"ci{100 * (1 - a):g}": [float(x) for x in np.quantile(draws, [a / 2, 1 - a / 2])] for a in alphas}


def interval_nll(center_s: np.ndarray) -> dict:
    """Fit bias b and jitter s when the printed minute only says the event lies within +-30 s of it."""
    def nll(p, e=center_s):
        s = np.exp(p[1])
        return -np.sum(np.log(np.clip(ndtr((e - p[0] + 30) / s) - ndtr((e - p[0] - 30) / s), 1e-300, None)))
    best = min((minimize(nll, [np.mean(center_s), x0], method="Nelder-Mead",
                         options={"xatol": 1e-4, "fatol": 1e-6, "maxiter": 4000}) for x0 in (-1.0, 1.0, 2.5)), key=lambda r: r.fun)
    return {"bias_s": float(best.x[0]), "jitter_s": float(np.exp(best.x[1])), "nll": float(best.fun)}


def eot_dec(engine, jd_utc: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Equation of time (days), declination (radians) and UT1-UTC (days) of the apparent Sun."""
    t = engine.ts.from_datetimes([jd_to_datetime_utc(float(x)) for x in jd_utc])
    ra, dec, _ = engine.earth.at(t).observe(engine.sun).apparent().radec(epoch="date")
    dut = np.array(t.dut1) / 86400
    eot = np.asarray(wrap_180(np.array(t.gast) * 15 - ra._degrees - ((jd_utc + dut - 0.5) % 1) * 360 + 180)) / 360
    return eot, dec.radians, dut


def horizon_s(eot, dec, dut, lat: float, lon_east: float, dep_arcmin: float, sign: int) -> np.ndarray:
    """IST seconds at which the Sun's centre is dep_arcmin below a flat geocentric horizon (sign -1 rise, +1 set)."""
    la = np.radians(lat)
    h = np.degrees(np.arccos((np.sin(np.radians(-dep_arcmin / 60)) - np.sin(la) * np.sin(dec)) / (np.cos(la) * np.cos(dec)))) / 360
    return (0.5 + (82.5 - lon_east) / 360 - eot - dut + sign * h) * 86400


def horizon_table(engine, jd0: np.ndarray, lat: float, lon_east: float, sign: int, instant: str) -> np.ndarray:
    """Predicted rise/set IST seconds when the Sun's place is taken at `instant` instead of at the event."""
    fixed = {"local noon": jd0 + 0.5 + (82.5 - lon_east) / 360, "0h UT": jd0 + 5.5 / 24, "12h UT": jd0 + 17.5 / 24}.get(instant)
    shift = {"event": 0.0, "event + 5.5 h": 5.5 / 24, "event - 5.5 h": -5.5 / 24}.get(instant)
    t = jd0 + (6 if sign < 0 else 18) / 24
    for _ in range(5):
        s = horizon_s(*eot_dec(engine, t + shift if fixed is None else fixed), lat, lon_east, 47, sign)
        t = jd0 + s / 86400
    return s


def fewest_misses(errors_s: np.ndarray) -> int:
    """Fewest printed minutes contradicted by any single offset (each error allows a 60 s wide offset window)."""
    edges = np.concatenate([errors_s - 30, errors_s + 30])
    return int(len(errors_s) - max(np.sum((errors_s - 30 <= b + 1e-9) & (b <= errors_s + 30 + 1e-9)) for b in edges))


def main() -> None:
    ref = json.loads((ROOT / "data/golden_vectors/imd_1946_heldout.json").read_text(encoding="utf-8"))
    days = ref["daily"][:365]  # Saka 1946 proper; Chaitra 1947 is outside the primary window
    n = len(days)
    engine = get_engine("skyfield_de440s", ROOT)
    profile = ProfileRegistry(ROOT / "data/profiles").get("imd_pac_variable_ayanamsa_de440_v1")
    loc = load_benchmark_locations(ROOT)["IMD_Central_Station"]
    ymd = [tuple(map(int, d["gregorian_date"].split("-"))) for d in days]
    jd0 = np.array([gregorian_to_jd(*x) for x in ymd]) - 5.5 / 24  # 0h IST as JD(UTC)
    out: dict = {"protocol": "research/heldout_saka1946_protocol.md", "n_days": n}

    # --- C1, C2, C7: event endings, every printed ending counted once ---
    lo, hi = jd0[0] - 1, jd0[-1] + 3
    karana = _find_angular_crossings(lambda t: engine.compute_state(profile, t).elongation_deg, lo, hi, 6.0, 0.25,
                                     "tithi_boundary", profile, engine.engine_id, loc.location_id, sector_count=60)
    predicted = {"tithi": find_tithi_boundaries(engine, profile, lo, hi), "karana": karana,
                 "nakshatra": find_nakshatra_boundaries(engine, profile, lo, hi), "yoga": find_yoga_boundaries(engine, profile, lo, hi)}
    resid, day_idx, out["events"] = {}, {}, {}
    for kind, events in predicted.items():
        t = np.array([e.jd_ut for e in events])
        err, idx, unmatched = [], [], []
        for k, d in enumerate(days):
            for h in d[f"{kind}_end_ist_hours"]:
                delta = (t - (jd0[k] + h / 24)) * 86400
                j = np.argmin(np.abs(delta))
                if abs(delta[j]) <= MATCH_DAYS * 86400:
                    err.append(delta[j]); idx.append(k)
                else:
                    unmatched.append([d["gregorian_date"], h, float(delta[j])])
        e, i = np.array(err), np.array(idx)
        resid[kind], day_idx[kind] = e, i
        out["events"][kind] = {
            "printed_endings": len(err) + len(unmatched), "matched": len(err), "unmatched": unmatched,
            "mae_s": float(np.abs(e).mean()), "mae": block_ci([i], lambda a: np.abs(e[a]).mean(), n),
            "mean_s": float(e.mean()), "mean": block_ci([i], lambda a: e[a].mean(), n),
            "sd_s": float(e.std(ddof=1)), "max_abs_s": float(np.abs(e).max()), "n_over_30s": int((np.abs(e) > 30).sum()),
            "interval_censored": interval_nll(e), "lag1_autocorrelation": float(np.corrcoef(e[:-1], e[1:])[0, 1]),
        }
    for a, b in (("yoga", "tithi"), ("yoga", "nakshatra"), ("nakshatra", "tithi")):
        out[f"{a}_minus_{b}_mean_s"] = {
            "estimate": float(resid[a].mean() - resid[b].mean()),
            **block_ci([day_idx[a], day_idx[b]], lambda p, q, a=a, b=b: resid[a][p].mean() - resid[b][q].mean(), n)}

    # --- C3: printed true ayanamsa at each Saka month start (0h TT) ---
    starts = [date(2024, 3, 21), date(2024, 4, 21), date(2024, 5, 22), date(2024, 6, 22), date(2024, 7, 23), date(2024, 8, 23),
              date(2024, 9, 23), date(2024, 10, 23), date(2024, 11, 22), date(2024, 12, 22), date(2025, 1, 21), date(2025, 2, 20), date(2025, 3, 22)]
    diff = [(ayanamsa_deg(profile, gregorian_to_jd(s.year, s.month, s.day), scale="TT") - a) * 3600
            for s, a in zip(starts, ref["printed_true_ayanamsa_deg"])]
    out["ayanamsa_minus_printed_arcsec"] = {"values": diff, "mean": float(np.mean(diff)), "max_abs": float(np.max(np.abs(diff)))}

    # --- C4, C5: daily 1" longitudes at 0h TT ---
    jdt = np.array([gregorian_to_jd(*x) for x in ymd])
    lon = [ref["longitudes_0h_tt"][d["gregorian_date"]] for d in days]
    st = [engine.compute_state(profile, float(j), scale="TT") for j in jdt]
    sun = np.array([float(wrap_180(s.sun_sidereal_lon_deg - x["sun_nirayana_deg"])) * 3600 for s, x in zip(st, lon)])
    moon = np.array([float(wrap_180(s.moon_sidereal_lon_deg - x["moon_nirayana_deg"])) * 3600 for s, x in zip(st, lon)])
    out["longitude_outliers"] = [[days[k]["gregorian_date"], float(sun[k]), float(moon[k])] for k in range(n) if abs(sun[k]) > 5 or abs(moon[k]) > 5]
    ok = np.flatnonzero((np.abs(sun) <= 5) & (np.abs(moon) <= 5))
    ahead = [engine.compute_state(profile, float(j) + 0.01, scale="TT") for j in jdt]
    speed = np.array([float(wrap_180(b.moon_sidereal_lon_deg - a.moon_sidereal_lon_deg)) * 3600 / 864 for a, b in zip(st, ahead)])
    sel = lambda a: ok[a]
    out["longitudes"] = {
        "n": len(ok), "sun_mean_arcsec": float(sun[ok].mean()), "moon_mean_arcsec": float(moon[ok].mean()),
        "sun_mae_arcsec": float(np.abs(sun[ok]).mean()), "moon_mae_arcsec": float(np.abs(moon[ok]).mean()),
        "sun_mean": block_ci([ok], lambda a: sun[sel(a)].mean(), n), "moon_mean": block_ci([ok], lambda a: moon[sel(a)].mean(), n),
        "sun_minus_moon_arcsec": float((sun - moon)[ok].mean()), "sun_minus_moon": block_ci([ok], lambda a: (sun - moon)[sel(a)].mean(), n),
        "moon_speed_slope_s": float(np.polyfit(speed[ok], moon[ok], 1)[0]),
        "moon_speed_slope": block_ci([ok], lambda a: np.polyfit(speed[sel(a)], moon[sel(a)], 1)[0], n)}

    # --- C6: sunrise/sunset under different solar-position instants ---
    obs = {-1: np.array([d["sunrise_ist_hours"] for d in days]) * 3600, 1: np.array([d["sunset_ist_hours"] for d in days]) * 3600}
    out["sunrise_sunset"] = {}
    for name in ("event", "local noon", "event + 5.5 h"):
        e = {sign: horizon_table(engine, jd0, loc.latitude_deg, loc.longitude_deg, sign, name) - obs[sign] for sign in (-1, 1)}
        r, s_ = interval_nll(e[-1]), interval_nll(e[1])
        out["sunrise_sunset"][name] = {"sunrise": r, "sunset": s_, "joint_nll": r["nll"] + s_["nll"],
                                       "fewest_minutes_missed_by_one_offset": fewest_misses(np.concatenate([e[-1], e[1]])), "n": 2 * n}
    rise_jd = jd0 + horizon_table(engine, jd0, loc.latitude_deg, loc.longitude_deg, -1, "event") / 86400
    solver = [find_local_sunrise_sunset(engine, profile, *x, loc)[0].jd_ut for x in ymd[::30]]
    out["sunrise_formula_vs_solver_max_s"] = float(np.abs(np.array(solver) - rise_jd[::30]).max() * 86400)

    def sun_radec(jd_utc):
        t = engine.ts.from_datetimes([jd_to_datetime_utc(float(x)) for x in jd_utc])
        ra, dec, _ = engine.earth.at(t).observe(engine.sun).apparent().radec(epoch="date")
        return t, ra._degrees, dec.radians
    noon = jd0 + 0.5 + (82.5 - loc.longitude_deg) / 360

    # Printed local apparent noon (central station) and equation of time, both to one second.
    have = np.array([d["local_noon_central_station_ist_s"] is not None for d in days])
    printed_noon = np.array([d["local_noon_central_station_ist_s"] or 0 for d in days], float)
    printed_eot = np.array([d["equation_of_time_s"] for d in days], float)
    transit = noon
    for _ in range(3):
        t, ra, _dec = sun_radec(transit)
        transit = transit - np.asarray(wrap_180(np.array(t.gast) * 15 + loc.longitude_deg - ra)) / 360.98564736629
    noon_err = (transit - jd0) * 86400 - printed_noon
    misprint = have & (np.abs(noon_err) > 30)  # whole-minute printing errors, listed rather than silently dropped
    out["noon_misprints"] = [[days[k]["gregorian_date"], float(noon_err[k])] for k in np.flatnonzero(misprint)]
    have &= ~misprint
    out["local_noon_1s"] = {"n": int(have.sum()), "mean_s": float(noon_err[have].mean()), "sd_s": float(noon_err[have].std(ddof=1)), "max_abs_s": float(np.abs(noon_err[have]).max())}
    out["equation_of_time_1s"] = {}
    for name, jd in {"0h UT": jdt, "local noon": noon, "12h UT": jdt + 0.5, "0h IST": jd0}.items():
        d = eot_dec(engine, jd)[0] * 86400 - printed_eot
        out["equation_of_time_1s"][name] = {"mean_s": float(d.mean()), "sd_s": float(d.std(ddof=1)), "max_abs_s": float(np.abs(d).max())}

    # --- C8: sunrise Tithi labels and Amanta month names ---
    conj = find_conjunctions(engine, profile, jd0[0] - 40, jd0[-1] + 45)
    ingr = find_solar_ingresses(engine, profile, jd0[0] - 40, jd0[-1] + 45)
    bad_t, bad_m, statuses = [], [], {}
    for k, d in enumerate(days):
        tithi = 1 + int(engine.compute_state(profile, float(rise_jd[k])).elongation_deg // 12)
        month, status = determine_lunar_month(engine, profile, float(rise_jd[k]), conj, ingr)
        statuses[status] = statuses.get(status, 0) + 1
        if tithi != d["tithi_index_at_sunrise"]:
            bad_t.append([d["gregorian_date"], tithi, d["tithi_index_at_sunrise"]])
        if LUNAR_MONTH_NAMES.index(month) != d["lunar_month_index"]:
            bad_m.append([d["gregorian_date"], month, LUNAR_MONTH_NAMES[d["lunar_month_index"]]])
    seq = [d["tithi_index_at_sunrise"] for d in days]
    steps = [(b - a) % 30 for a, b in zip(seq, seq[1:])]
    out["labels"] = {"n": n, "tithi_mismatch": bad_t, "month_mismatch": bad_m, "month_status_counts": statuses,
                     "repeated_tithi_days": steps.count(0), "skipped_tithi_days": steps.count(2)}
    path = ROOT / "results/processed/e1_saka1946_heldout.json"
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
