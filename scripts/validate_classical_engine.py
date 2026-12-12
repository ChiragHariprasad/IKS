"""External and independent checks of the classical engine, month rule, root solver and rational arithmetic."""
from __future__ import annotations

import json
import math
import re
from fractions import Fraction as F
from pathlib import Path

import numpy as np
from skyfield.framelib import ecliptic_frame

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.calendar.assignment import LUNAR_MONTH_NAMES, determine_lunar_month
from beyond_panchanga.events.solver import find_conjunctions, find_local_sunrise_sunset, find_solar_ingresses, find_tithi_boundaries
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time.scales import gregorian_to_jd, load_benchmark_locations, wrap_180

ROOT = Path(__file__).resolve().parents[1]

# Rashtriya Panchang 1946 SE, printed p. 186: mean longitudes "by Surya-siddhanta computation",
# 21 March 2024, 5h30m IST. IMD prints apogees + 180 degrees; that half turn is removed here.
IMD_SS = {"sun": (11, 4, 27, 23.79), "sun_apogee": (2, 17, 17, 43.23), "moon": (3, 15, 45, 51.35),
          "moon_apogee": (5, 0, 28, 40.74), "moon_node": (11, 26, 23, 39.12)}
IMD_SS_JD = 2460390.5


# --- Dershowitz & Reingold, modern Hindu calendar, written from the published definitions ---
YEAR = F(1577917828, 4320000)
MONTH = F(1577917828, 57753336)
CREATION = 1955880000 * YEAR  # days from creation to the Kali epoch


def dr_sine_entry(k: int) -> float:
    exact = 3438 * math.sin(math.radians(k * 3.75))
    error = 0.215 * np.sign(exact) * np.sign(abs(exact) - 1716)
    return math.floor(exact + error + 0.5) / 3438


DR_TABLE = [dr_sine_entry(k) for k in range(97)]


def dr_sine(deg: float) -> float:
    e = deg / 3.75
    lo, hi, f = math.floor(e), math.ceil(e), e % 1
    return f * DR_TABLE[hi] + (1 - f) * DR_TABLE[lo]


def dr_arcsin(x: float) -> float:
    if x < 0:
        return -dr_arcsin(-x)
    k = next(i for i in range(25) if x <= DR_TABLE[i])
    below = DR_TABLE[k - 1] if k else 0.0
    return 3.75 * (k - 1 + (x - below) / (DR_TABLE[k] - below)) if k else 0.0


def dr_mean(t: F, period: F) -> float:
    turns = (t + CREATION) / period
    return float(turns - math.floor(turns)) * 360


def dr_true(t: F, period: F, size: F, anomalistic: F, change: F) -> float:
    offset = dr_sine(dr_mean(t, anomalistic))
    contraction = abs(offset) * float(change) * float(size)
    return (dr_mean(t, period) - dr_arcsin(offset * (float(size) - contraction))) % 360


def dr_longitudes(t: F, moon_apogee_revs: int) -> tuple[float, float]:
    sun = dr_true(t, YEAR, F(14, 360), F(1577917828000, 4320000000 - 387), F(1, 42))
    moon = dr_true(t, MONTH, F(32, 360), F(1577917828, 57753336 - moon_apogee_revs), F(1, 96))
    return sun, moon


def arcsec(a: float, b: float) -> float:
    return float(wrap_180(a - b)) * 3600


def main() -> None:
    reg = ProfileRegistry(ROOT / "data/profiles")
    sid, de = get_engine("siddhanta_exact", ROOT), get_engine("skyfield_de440s", ROOT)
    out: dict = {}

    # 1. IMD's own Surya-siddhanta computation, all five Sun/Moon elements.
    out["imd_surya_siddhanta_2024"] = {}
    for pid in ("saura_paksa_burgess_v1", "ardharatrike_paksa_v1", "arya_paksa_commentary_v1"):
        p = reg.get(pid)
        e, c, days = p.epoch, p.constants, p.constants.civil_days_in_period.value
        t = F(IMD_SS_JD) - F(e.julian_date_epoch.value).limit_denominator(10**9)
        mean = lambda init, rev, period=days: sid._mean_lon_deg(init.value, int(rev.value or 0), period, t)
        ours = {"sun": mean(e.initial_sun_deg, c.sun_revolutions), "moon": mean(e.initial_moon_deg, c.moon_revolutions),
                "sun_apogee": mean(p.manda.sun_apogee_deg, p.manda.sun_apogee_rev_per_kalpa, 1000 * days),
                "moon_apogee": mean(e.initial_moon_apogee_deg, c.moon_apogee_revolutions), "moon_node": mean(e.initial_moon_node_deg, c.moon_node_revolutions)}
        ref = {k: s * 30 + d + m / 60 + x / 3600 for k, (s, d, m, x) in IMD_SS.items()}
        out["imd_surya_siddhanta_2024"][pid] = {k: arcsec(ours[k], ref[k]) for k in ref}

    # 2. True longitudes against the Dershowitz-Reingold formulation, 2000 instants over 500-2100 CE.
    rng = np.random.default_rng(20261212)
    p = reg.get("saura_paksa_rsine_v1")
    epoch = F(p.epoch.julian_date_epoch.value).limit_denominator(10**9)
    jds = np.sort(rng.uniform(1903682.5, 2488069.5, 2000))
    rows, tithi_same = [], {488203: 0, 488199: 0}
    for jd in jds:
        st = sid.compute_state(p, float(jd))
        t = F(float(jd)).limit_denominator(10**9) - epoch
        for revs in (488203, 488199):
            s, m = dr_longitudes(t, revs)
            rows.append((revs, arcsec(st.sun_sidereal_lon_deg, s), arcsec(st.moon_sidereal_lon_deg, m)))
            tithi_same[revs] += int(st.elongation_deg // 12 == ((m - s) % 360) // 12)
    out["dershowitz_reingold_true_longitudes"] = {"n": len(jds)}
    for revs in (488203, 488199):
        a = np.abs(np.array([r[1:] for r in rows if r[0] == revs]))
        out["dershowitz_reingold_true_longitudes"][f"moon_apogee_revs_{revs}"] = {
            "sun_max_arcsec": float(a[:, 0].max()), "moon_max_arcsec": float(a[:, 1].max()), "moon_mean_abs_arcsec": float(a[:, 1].mean()),
            "tithi_agreement": tithi_same[revs] / len(jds)}

    # 3. Month names and the intercalary month in Saka 1948, against every printed daily label.
    imd = reg.get("imd_pac_variable_ayanamsa_de440_v1")
    loc = load_benchmark_locations(ROOT)["IMD_Central_Station"]
    daily = json.loads((ROOT / "data/golden_vectors/imd_1948se_daily.json").read_text(encoding="utf-8"))
    j0 = gregorian_to_jd(2026, 3, 22) - 45
    conj, ingr = find_conjunctions(de, imd, j0, j0 + 460), find_solar_ingresses(de, imd, j0, j0 + 460)
    stems = ["chait", "vais", "jyai", "ash", "shra", "bha", "asv", "kart", "marg", "paus", "magh", "phal"]
    wrong, unread, adhika_days, steps, prev = [], [], 0, {0: 0, 1: 0, 2: 0}, None
    for d in daily:
        y, m, dd = map(int, d["gregorian_date"].split("-"))
        rise = find_local_sunrise_sunset(de, imd, y, m, dd, loc, include_sunset=False)[0].jd_ut
        name, status = determine_lunar_month(de, imd, rise, conj, ingr)
        tithi = int(de.compute_state(imd, rise).elongation_deg // 12)
        if prev is not None:
            steps[(tithi - prev) % 30] += 1
        prev = tithi
        label = re.match(r"\s*\(([^)]*)\)", d["tithi_raw"])
        low = label.group(1).lower() if label else ""
        idx = next((i for i, s in enumerate(stems) if s in low), None)
        if idx is None:
            unread.append([d["gregorian_date"], d["tithi_raw"][:40]])
            continue
        printed_adhika = "mala" in low or "adhik" in low
        adhika_days += printed_adhika
        if idx != LUNAR_MONTH_NAMES.index(name) or printed_adhika != (status == "adhika"):
            wrong.append([d["gregorian_date"], label.group(1), name, status])
    out["saka1948_month_labels"] = {"n": len(daily), "unreadable": unread, "mismatch": wrong, "printed_adhika_days": adhika_days,
                                    "repeated_tithi_days": steps[0], "skipped_tithi_days": steps[2]}

    # 4. Intercalary and suppressed months 1900-2050: two independent ephemerides under one rule.
    lists = {}
    for eng in (de, get_engine("astronomy_engine_vsop", ROOT)):
        lo, hi = gregorian_to_jd(1900, 1, 1), gregorian_to_jd(2050, 12, 31)
        c = [x.jd_ut for x in find_conjunctions(eng, imd, lo, hi)]
        g = np.array([x.jd_ut for x in find_solar_ingresses(eng, imd, lo, hi)])
        counts = [(a, int(((g >= a) & (g < b)).sum())) for a, b in zip(c, c[1:])]
        margin = [min(abs(g - a)) * 24 for a, n in counts]
        lists[eng.engine_id] = {"adhika": [round(a) for a, n in counts if n == 0], "kshaya": [round(a) for a, n in counts if n == 2],
                                "lunations": len(counts), "closest_ingress_hours": float(min(margin))}
    a, b = lists.values()
    out["intercalation_1900_2050"] = {"lunations": a["lunations"], "adhika": len(a["adhika"]), "kshaya": len(a["kshaya"]),
                                      "engines_agree": a["adhika"] == b["adhika"] and a["kshaya"] == b["kshaya"],
                                      "kshaya_new_moon_jd": a["kshaya"], "closest_ingress_hours": a["closest_ingress_hours"]}

    # 5. Root accuracy: re-solve in a split (day + fraction) TT coordinate that float64 resolves to nanoseconds.
    ev = find_tithi_boundaries(de, imd, gregorian_to_jd(2026, 3, 22), gregorian_to_jd(2026, 9, 22))
    diffs = []
    for x in ev:
        tt0 = de.ts.from_datetime(__import__("datetime").datetime.fromisoformat(x.ist_iso)).tt
        day = math.floor(tt0)
        target = round(x.target_deg / 12) * 12

        def g(frac):
            e = de.earth.at(de.ts.tt_jd(day, frac))
            s = e.observe(de.sun).apparent().frame_latlon(ecliptic_frame)[1].degrees
            m = e.observe(de.moon).apparent().frame_latlon(ecliptic_frame)[1].degrees
            return float(wrap_180(m - s - target))
        f0, f1 = tt0 - day, tt0 - day + 1e-4
        for _ in range(6):  # secant
            y0, y1 = g(f0), g(f1)
            if y1 == y0:
                break
            f0, f1 = f1, f1 - y1 * (f1 - f0) / (y1 - y0)
        diffs.append((tt0 - (day + f1)) * 86400)
    out["root_accuracy"] = {"n": len(diffs), "max_abs_ms": float(np.max(np.abs(diffs)) * 1e3), "rms_ms": float(np.sqrt(np.mean(np.square(diffs))) * 1e3),
                            "brent_xtol_us": 1e-9 * 86400e6, "jd_float64_spacing_us": float(np.spacing(2461121.5) * 86400e6)}

    # 6. What exact rational mean motion buys over float64, from 3102 BCE (and before) to 2100 CE.
    c = p.constants
    worst = 0.0
    for t in rng.uniform(-400000, 1.95e6, 5000):
        exact = sid._mean_lon_deg(0.0, c.moon_revolutions.value, c.civil_days_in_period.value, F(float(t)))
        approx = (float(t) * c.moon_revolutions.value / c.civil_days_in_period.value * 360) % 360
        worst = max(worst, abs(arcsec(exact, approx)))
    out["float64_vs_rational_mean_moon_max_arcsec"] = worst

    (ROOT / "results/processed/e1_classical_validation.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
