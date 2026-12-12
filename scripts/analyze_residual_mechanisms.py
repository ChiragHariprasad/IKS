"""Explain the E1 residuals: anchor rounding, lunar ephemeris offset, sunrise instant, clock offset, city tables.

Nothing here changes a profile. Saka 1948 is development data; Saka 1946 is the held-out year.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

import numpy as np
from scipy.optimize import minimize, minimize_scalar
from scipy.special import ndtr
from scipy.stats import chi2

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate_saka1946_heldout import (  # noqa: E402
    MATCH_DAYS, ROOT, block_ci, eot_dec, fewest_misses, horizon_s, horizon_table, interval_nll,
)

from beyond_panchanga.astronomy import get_engine  # noqa: E402
from beyond_panchanga.benchmark.diagnostics import parse_all_hm  # noqa: E402
from beyond_panchanga.coordinates.sidereal import ayanamsa_deg  # noqa: E402
from beyond_panchanga.events import find_nakshatra_boundaries, find_tithi_boundaries, find_yoga_boundaries  # noqa: E402
from beyond_panchanga.profiles import ProfileRegistry  # noqa: E402
from beyond_panchanga.time.scales import gregorian_to_jd, load_benchmark_locations, wrap_180  # noqa: E402

GOLD = ROOT / "data/golden_vectors"
MONTH_STARTS_1946 = [date(2024, 3, 21), date(2024, 4, 21), date(2024, 5, 22), date(2024, 6, 22), date(2024, 7, 23),
                     date(2024, 8, 23), date(2024, 9, 23), date(2024, 10, 23), date(2024, 11, 22), date(2024, 12, 22),
                     date(2025, 1, 21), date(2025, 2, 20), date(2025, 3, 22)]


def load(name: str):
    return json.loads((GOLD / name).read_text(encoding="utf-8"))


def printed_ayanamsas() -> list[tuple[str, float, float]]:
    out = [(s.isoformat(), gregorian_to_jd(s.year, s.month, s.day), a)
           for s, a in zip(MONTH_STARTS_1946, load("imd_1946_heldout.json")["printed_true_ayanamsa_deg"])]
    for f in sorted((ROOT / "data/external_manifests/imd_1948se_raw").glob("*.html")):
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", f.read_text(encoding="utf-8", errors="replace")))
        m = re.search(r"Ayanamsa \(1st \w+\): (\d+)° ?(\d+)′ ?(\d+)″.*?Julian Day: ?(\d+\.\d)", text)
        if m:
            out.append((f.stem, float(m[4]), int(m[1]) + int(m[2]) / 60 + int(m[3]) / 3600 if int(m[3]) < 60 else float("nan")))
    return out


def normal_window_nll(e: np.ndarray, b: float, s: float) -> float:
    return -float(np.sum(np.log(np.clip(ndtr((e - b + 30) / s) - ndtr((e - b - 30) / s), 1e-300, None))))


def profile_bias(groups: list[np.ndarray]) -> dict:
    """Profile likelihood for one shared bias; every group keeps its own jitter."""
    grid = np.arange(-7, 2.0001, 0.05)
    cost = [sum(minimize_scalar(lambda x, e=e, b=b: normal_window_nll(e, b, np.exp(x)), bounds=(-3, 3), method="bounded").fun
                for e in groups) for b in grid]
    i = int(np.argmin(cost))
    ok = grid[np.array(cost) <= cost[i] + 1.92]
    return {"bias_s": float(grid[i]), "ci95": [float(ok[0]), float(ok[-1])], "nll": float(cost[i])}


def main() -> None:
    engine = get_engine("skyfield_de440s", ROOT)
    reg = ProfileRegistry(ROOT / "data/profiles")
    imd, consistent = reg.get("imd_pac_variable_ayanamsa_de440_v1"), reg.get("modern_iau2006_consistent_v1")
    out: dict = {}

    # 1. Printed values are rounded to 1", so each one confines the anchor correction to a 1" interval.
    printed = printed_ayanamsas()
    out["anchor"] = {"n_printed": len(printed), "illegible": [p[0] for p in printed if np.isnan(p[2])]}
    for name, prof in (("imd_eq5", imd), ("iau2006_2000a", consistent)):
        d = np.array([(a - ayanamsa_deg(prof, j, scale="TT")) * 3600 for _, j, a in printed if not np.isnan(a)])
        out["anchor"][name] = {"lower_arcsec": float(d.max() - 0.5), "upper_arcsec": float(d.min() + 0.5), "n_consistent": len(d)}

    # 2. 0.0001" Nirlon longitudes: what is left for the Sun and the Moon once the anchor is bounded.
    rows = load("imd_1947_1948_out_of_sample.json")["nirlon_daily_0h_tt"]
    jd = np.array([gregorian_to_jd(*map(int, r["gregorian_date"].split("-"))) for r in rows])
    out["nirlon"] = {"n": len(rows)}
    for name, prof in (("imd_eq5", imd), ("iau2006_2000a", consistent)):
        st = [engine.compute_state(prof, float(j), scale="TT") for j in jd]
        st2 = [engine.compute_state(prof, float(j) + 0.01, scale="TT") for j in jd]
        sun = np.array([float(wrap_180(s.sun_sidereal_lon_deg - r["sun_nirayana_deg"])) * 3600 for s, r in zip(st, rows)])
        moon = np.array([float(wrap_180(s.moon_sidereal_lon_deg - r["moon_nirayana_deg"])) * 3600 for s, r in zip(st, rows)])
        speed = np.array([float(wrap_180(b.moon_sidereal_lon_deg - a.moon_sidereal_lon_deg)) * 3600 / 864 for a, b in zip(st, st2)])
        idx, n = np.arange(len(rows)), len(rows)
        out["nirlon"][name] = {
            "sun_mean_arcsec": float(sun.mean()), "sun_sd_arcsec": float(sun.std(ddof=1)), "sun_mean": block_ci([idx], lambda a, s=sun: s[a].mean(), n, (0.05,)),
            "moon_mean_arcsec": float(moon.mean()), "moon_sd_arcsec": float(moon.std(ddof=1)), "moon_mean": block_ci([idx], lambda a, s=moon: s[a].mean(), n, (0.05,)),
            "moon_minus_sun_arcsec": float((moon - sun).mean()), "moon_minus_sun": block_ci([idx], lambda a, s=moon - sun: s[a].mean(), n, (0.05,)),
            "moon_speed_slope_s": float(np.polyfit(speed, moon, 1)[0]),
            "moon_speed_slope": block_ci([idx], lambda a, s=moon, v=speed: np.polyfit(v[a], s[a], 1)[0], n, (0.05,)),
            "moon_sd_after_slope_arcsec": float((moon - np.polyval(np.polyfit(speed, moon, 1), speed)).std(ddof=2)),
            "sun_lag1_autocorrelation": float(np.corrcoef(sun[:-1], sun[1:])[0, 1])}

    # 3. One clock offset for all minute-rounded event tables, or one per element?
    d46, d48 = load("imd_1946_heldout.json")["daily"][:365], load("imd_1948se_daily.json")
    out["clock_offset"], out["events"], every = {}, {}, []
    for year, days in (("1946", d46), ("1948", d48)):
        jd0 = np.array([gregorian_to_jd(*map(int, d["gregorian_date"].split("-"))) for d in days]) - 5.5 / 24
        resid = {}
        for kind, find in (("tithi", find_tithi_boundaries), ("nakshatra", find_nakshatra_boundaries), ("yoga", find_yoga_boundaries)):
            t = np.array([e.jd_ut for e in find(engine, imd, jd0[0] - 1, jd0[-1] + 3)])
            e, at, printed_n = [], [], 0
            for k, d in enumerate(days):
                for h in (d[f"{kind}_end_ist_hours"] if year == "1946" else parse_all_hm(d[f"{kind}_raw"])):
                    x = (t - (jd0[k] + h / 24)) * 86400
                    x = x[np.argmin(np.abs(x))]
                    printed_n += 1
                    if abs(x) <= MATCH_DAYS * 86400:
                        e.append(x)
                        at.append(k)
            e, at = np.array(e), np.array(at)
            resid[kind] = e
            out["events"].setdefault(year, {})[kind] = {
                "printed": printed_n, "matched": len(e), "mae_s": float(np.abs(e).mean()), "mae": block_ci([at], lambda a, e=e: np.abs(e[a]).mean(), len(days), (0.05,)),
                "mean_s": float(e.mean()), "mean": block_ci([at], lambda a, e=e: e[a].mean(), len(days), (0.05,)), "sd_s": float(e.std(ddof=1)),
                "max_abs_s": float(np.abs(e).max()), "n_over_30s": int((np.abs(e) > 30).sum()), "jitter_s": interval_nll(e)["jitter_s"]}
        own = {k: profile_bias([e]) for k, e in resid.items()}
        shared = profile_bias(list(resid.values()))
        lr = 2 * (shared["nll"] - sum(v["nll"] for v in own.values()))
        out["clock_offset"][year] = {"per_element": own, "shared": shared, "lr": lr, "p": float(chi2.sf(lr, 2))}
        every += list(resid.values())
    both = profile_bias(every)
    lr = 2 * (both["nll"] - sum(v["nll"] for y in ("1946", "1948") for v in out["clock_offset"][y]["per_element"].values()))
    out["clock_offset"]["both_years"] = {"shared": both, "lr": lr, "df": 5, "p": float(chi2.sf(lr, 5))}

    # 4. At which instant does IMD take declination and equation of time for sunrise and sunset?
    loc = load_benchmark_locations(ROOT)["IMD_Central_Station"]
    out["sunrise_instant"] = {}
    for year, days in (("1946", d46), ("1948", d48)):
        jd0 = np.array([gregorian_to_jd(*map(int, d["gregorian_date"].split("-"))) for d in days]) - 5.5 / 24
        obs = {-1: np.array([d["sunrise_ist_hours"] for d in days]) * 3600, 1: np.array([d["sunset_ist_hours"] for d in days]) * 3600}
        result = {}
        for name in ("event", "local noon", "0h UT", "12h UT", "event + 5.5 h", "event - 5.5 h"):
            e = {sign: horizon_table(engine, jd0, loc.latitude_deg, loc.longitude_deg, sign, name) - obs[sign] for sign in (-1, 1)}
            both_e = np.concatenate([e[-1], e[1]])
            rise, sset = interval_nll(e[-1]), interval_nll(e[1])
            result[name] = {"sunrise": rise, "sunset": sset, "joint_nll": rise["nll"] + sset["nll"],
                            "fewest_minutes_missed_by_one_offset": fewest_misses(both_e),
                            "single_offset_interval_s": [float(both_e.max() - 30), float(both_e.min() + 30)]}
        out["sunrise_instant"][year] = {"n_times": 2 * len(days), **result}

    # 5. City tables: can station coordinates and depression absorb the seasonal residual? Fit and test on alternate 28-day blocks.
    out["city_tables"] = {}
    for city, v in load("imd_1947_1948_out_of_sample.json")["smrs_stations"].items():
        days = [d for d in v["rows"] if d.get("sunrise_ist_hours") and d.get("sunset_ist_hours")]
        jd0 = np.array([gregorian_to_jd(*map(int, d["gregorian_date"].split("-"))) for d in days]) - 5.5 / 24
        obs = np.array([[d["sunrise_ist_hours"], d["sunset_ist_hours"]] for d in days]).T * 3600
        lat, lon = v["printed_latitude_deg"], v["printed_longitude_deg"]
        ed = [eot_dec(engine, jd0 + h / 24) for h in (6.3, 18.2)]
        pred = lambda p: np.array([horizon_s(*ed[0], p[0], p[1], p[2], -1), horizon_s(*ed[1], p[0], p[1], p[2], 1)])
        train = (np.arange(len(days)) // 28) % 2 == 0
        cost = lambda p, m: normal_window_nll((pred(p) - obs)[:, m].ravel(), p[3], np.exp(p[4]))
        base = minimize(lambda q: cost([lat, lon, 50, q[0], q[1]], train), [1.0, 2.0], method="Nelder-Mead")
        start = [lat, lon, 50.0, *base.x]
        simplex = np.array([start] + [np.array(start) + d for d in np.diag([0.05, 0.05, 0.5, 1.0, 0.3])])
        fit = minimize(lambda p: cost(p, train), start, method="Nelder-Mead", options={"initial_simplex": simplex, "maxiter": 6000, "maxfev": 6000, "xatol": 1e-5, "fatol": 1e-6})
        out["city_tables"][city] = {
            "printed": [lat, lon], "fitted_lat_lon_depression": [float(x) for x in fit.x[:3]],
            "jitter_printed_s": float(np.exp(base.x[1])), "jitter_fitted_s": float(np.exp(fit.x[4])),
            "heldout_nll_printed": cost([lat, lon, 50, *base.x], ~train), "heldout_nll_fitted": cost(fit.x, ~train)}

    (ROOT / "results/processed/e1_residual_mechanisms.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
