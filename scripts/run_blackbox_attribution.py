"""Black-box attribution: recover the configuration of an independent program from its printed outputs only.

Run: uv run --with pyswisseph python scripts/run_blackbox_attribution.py
The black box is Swiss Ephemeris (Moshier theory, its own Delta T, rise/set and ayanamsa code) with a randomly
drawn configuration. The attributor uses DE440s through this repository and never sees that configuration.
Swiss Ephemeris stays outside the project dependencies because of its licence.
"""
from __future__ import annotations

import itertools
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import swisseph as swe
from scipy.interpolate import CubicSpline

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.attribution.identified_set import attribute
from beyond_panchanga.coordinates.sidereal import iau2006_2000a_true_precession_deg
from beyond_panchanga.time.scales import gregorian_to_jd
import erfa
from skyfield.framelib import ecliptic_frame

ROOT = Path(__file__).resolve().parents[1]
# Seed 20261212 was the development run (kept in e4_blackbox_attribution_development.json). It excluded the truth in
# exactly the 34 True Citra cases, because that candidate ignored the annual aberration of Spica. Only that was changed.
SEED = 20261213
TAU_EVENT_S, TAU_SUN_S = 40.0, 36.0  # frozen on Saka 1948: 30 s rounding plus 10 s and 6 s
STATIONS = {"central": (23 + 11 / 60, 82.5), "ujjain": (23 + 11 / 60, 75 + 46 / 60 + 6 / 3600), "delhi": (28.65, 77 + 13 / 60)}
FACTORS = {
    "solar altitude at sunrise": ["-47'", "-50'", "-34'", "-16'", "0'"],
    "station": list(STATIONS),
    "solar position instant": ["event", "event + 5.5 h"],
    "time scale": ["TT", "UT used as TT"],
    "ayanamsa": ["Lahiri true", "Lahiri mean", "Raman true", "Raman mean", "KP true", "KP mean", "True Citra", "tropical"],
    "critical instant": ["sunrise", "midnight"],
    "month naming": ["amanta", "purnimanta"],
}
REFERENCE = {k: v[0] for k, v in FACTORS.items()}
J2000_MEAN = {"Lahiri": 23.8570923, "Raman": 22.4107910, "KP": 23.7602400}  # published Swiss Ephemeris constants
CITRA_J2000 = 23.8400149
ELEMENTS = ("sunrise", "tithi", "nakshatra", "yoga")
SHAPE = tuple(len(v) for v in FACTORS.values())


class Library:
    """Predictions of this repository's DE440s model for every configuration, from splines over 2000-2030."""

    def __init__(self) -> None:
        eng = get_engine("skyfield_de440s", ROOT)
        lo, hi = gregorian_to_jd(1999, 11, 1), gregorian_to_jd(2030, 4, 1)
        tt = np.arange(lo, hi, 0.125)
        sun, moon = [], []
        for chunk in np.array_split(tt, 40):
            e = eng.earth.at(eng.ts.tt_jd(chunk))
            sun.append(e.observe(eng.sun).apparent().frame_latlon(ecliptic_frame)[1].degrees)
            moon.append(e.observe(eng.moon).apparent().frame_latlon(ecliptic_frame)[1].degrees)
        unwrap = lambda x: np.degrees(np.unwrap(np.radians(np.concatenate(x))))
        self.sun, self.moon = CubicSpline(tt, unwrap(sun)), CubicSpline(tt, unwrap(moon))
        day = np.arange(lo, hi)
        t = eng.ts.ut1_jd(day)
        ra, dec, _ = eng.earth.at(t).observe(eng.sun).apparent().radec(epoch="date")
        eot = (np.array(t.gast) * 15 - ra._degrees - ((day - 0.5) % 1) * 360 + 180 + 180) % 360 - 180
        self.eot, self.dec = CubicSpline(day, eot / 360), CubicSpline(day, dec.radians)
        self.dt = CubicSpline(day, (np.array(t.tt) - day))  # TT - UT1 in days
        p0 = iau2006_2000a_true_precession_deg(2451545.0) - np.degrees(erfa.nut06a(2451545.0, 0)[0])
        grid = np.arange(lo, hi, 1.0)
        true = np.array([iau2006_2000a_true_precession_deg(x) for x in grid]) - p0
        nut = np.degrees(erfa.nut06a(2400000.5, grid - 2400000.5)[0])
        self.p_true, self.p_mean = CubicSpline(grid, true), CubicSpline(grid, true - nut)
        self.lo, self.hi = lo, hi

    def ayanamsa(self, name: str, tt):
        if name == "tropical":
            return np.zeros_like(tt)
        if name == "True Citra":  # apparent place of Spica minus 180 degrees, so it carries the star's annual aberration
            ab = lambda t: -20.4955 / 3600 * np.cos(np.radians(self.sun(t) - 203.84)) / np.cos(np.radians(-2.05))
            return CITRA_J2000 + self.p_true(tt) + ab(tt) - ab(2451545.0)
        base, kind = name.split()
        return J2000_MEAN[base] + (self.p_true(tt) if kind == "true" else self.p_mean(tt))

    def angle(self, kind: str, aya: str, scale: str, ut):
        tt = ut + (self.dt(ut) if scale == "TT" else 0.0)
        s, m = self.sun(tt), self.moon(tt)
        if kind == "tithi":
            return m - s
        a = self.ayanamsa(aya, tt)
        return m - a if kind == "nakshatra" else m + s - 2 * a

    def ends(self, kind: str, aya: str, scale: str, lo: float, hi: float) -> np.ndarray:
        step = 12.0 if kind == "tithi" else 360 / 27
        t = np.linspace(lo, hi, int((hi - lo) * 12) + 2)
        v = self.angle(kind, aya, scale, t)
        k = np.arange(np.ceil(v[0] / step), np.floor(v[-1] / step) + 1) * step
        x = np.interp(k, v, t)
        for _ in range(4):
            slope = (self.angle(kind, aya, scale, x + 0.01) - self.angle(kind, aya, scale, x - 0.01)) / 0.02
            x = x - (self.angle(kind, aya, scale, x) - k) / slope
        return x

    def sunrise(self, alt_arcmin: float, station: str, shift_days: float, jd0_ut: float) -> float:
        """Sunrise as UT1 Julian Date for the civil day whose Greenwich midnight is jd0_ut."""
        lat, lon = np.radians(STATIONS[station][0]), STATIONS[station][1]
        t = jd0_ut + 0.25 - lon / 360
        for _ in range(4):
            at = t + shift_days
            h = np.degrees(np.arccos((np.sin(np.radians(alt_arcmin / 60)) - np.sin(lat) * np.sin(self.dec(at))) / (np.cos(lat) * np.cos(self.dec(at)))))
            t = jd0_ut + 0.5 - lon / 360 - self.eot(at) - h / 360
        return float(t)

    def month(self, aya: str, scale: str, t: float) -> tuple[int, float]:
        """Amanta month index at t and the distance (days) from the nearest new-moon/ingress coincidence or new moon."""
        grid = np.linspace(t - 32, t + 32, 400)
        el = self.angle("tithi", aya, scale, grid)
        k = np.arange(np.ceil(el[0] / 360), np.floor(el[-1] / 360) + 1) * 360
        nm = np.interp(k, el, grid)
        a, b = nm[nm <= t].max(), nm[nm > t].min()
        sid = lambda x: self.sun(x + self.dt(x)) - self.ayanamsa(aya, x + self.dt(x))
        r0, r1 = sid(a) / 30, sid(b) / 30
        idx = int(np.floor(r1)) % 12 if np.floor(r1) > np.floor(r0) else (int(np.floor(r1)) + 1) % 12
        guard = min(abs(t - a), abs(b - t), *(abs(x - round(x)) * 30 for x in (r0, r1)))
        return idx, float(guard)


class SwissBox:
    """Independent program under test. Everything here uses Swiss Ephemeris calls only."""

    SID = {"Lahiri": swe.SIDM_LAHIRI, "Raman": swe.SIDM_RAMAN, "KP": swe.SIDM_KRISHNAMURTI, "True Citra": swe.SIDM_TRUE_CITRA,
           "Fagan-Bradley": swe.SIDM_FAGAN_BRADLEY, "Surya-siddhanta": swe.SIDM_SURYASIDDHANTA, "Yukteshwar": swe.SIDM_YUKTESHWAR}

    def __init__(self, cfg: dict[str, str], station: tuple[float, float] | None = None) -> None:
        self.cfg, (self.lat, self.lon) = cfg, station or STATIONS[cfg["station"]]

    def lon_sun_moon_aya(self, ut: float) -> tuple[float, float, float]:
        et = ut + (swe.deltat_ex(ut, swe.FLG_MOSEPH) if self.cfg["time scale"] == "TT" else 0.0)
        s = swe.calc(et, swe.SUN, swe.FLG_MOSEPH)[0][0]
        m = swe.calc(et, swe.MOON, swe.FLG_MOSEPH)[0][0]
        name = self.cfg["ayanamsa"]
        if name == "tropical":
            return s, m, 0.0
        base = name if name in self.SID else name.rsplit(" ", 1)[0]
        swe.set_sid_mode(self.SID[base])
        flag = swe.FLG_MOSEPH | (swe.FLG_NONUT if name.endswith("mean") else 0)
        return s, m, swe.get_ayanamsa_ex(et, flag)[1]

    def angle(self, kind: str, ut: float) -> float:
        s, m, a = self.lon_sun_moon_aya(ut)
        return {"tithi": m - s, "nakshatra": m - a, "yoga": m + s - 2 * a}[kind] % 360

    def first_end(self, kind: str, ut: float) -> float:
        step = 12.0 if kind == "tithi" else 360 / 27
        v0 = self.angle(kind, ut)
        need = (np.floor(v0 / step) + 1) * step - v0
        lo, hi = 0.0, 1.4
        swept = lambda d: (self.angle(kind, ut + d) - v0) % 360 if d else 0.0
        for _ in range(45):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if swept(mid) < need else (lo, mid)
        return ut + (lo + hi) / 2

    def sunrise(self, jd0_ut: float) -> float:
        alt = self.cfg["solar altitude at sunrise"]
        start = jd0_ut - self.lon / 360
        flags = {"-34'": swe.BIT_DISC_CENTER, "-16'": swe.BIT_NO_REFRACTION, "0'": swe.BIT_DISC_CENTER | swe.BIT_NO_REFRACTION, "-50'": 0}
        if alt in flags:
            return swe.rise_trans(start, swe.SUN, swe.CALC_RISE | flags[alt], (self.lon, self.lat, 0.0), 1013.25, 15.0, swe.FLG_MOSEPH)[1][0]
        lo, hi = start + 0.15, start + 0.35  # IMD's 47 arcmin has no flag, so bisect the true altitude
        for _ in range(40):
            mid = (lo + hi) / 2
            pos = swe.calc_ut(mid, swe.SUN, swe.FLG_MOSEPH | swe.FLG_EQUATORIAL)[0]
            ha = np.radians(swe.sidtime(mid) * 15 + self.lon - pos[0])
            alt_deg = np.degrees(np.arcsin(np.sin(np.radians(self.lat)) * np.sin(np.radians(pos[1])) + np.cos(np.radians(self.lat)) * np.cos(np.radians(pos[1])) * np.cos(ha)))
            lo, hi = (mid, hi) if alt_deg < -47 / 60 else (lo, mid)
        return (lo + hi) / 2

    def month(self, ut: float) -> int:
        def new_moon(t, sign):
            e = self.angle("tithi", t)
            t = t - e / 12.19 if sign < 0 else t + (360 - e) / 12.19
            for _ in range(12):
                d = (self.angle("tithi", t) + 180) % 360 - 180
                t -= d / 12.19
            return t
        a, b = new_moon(ut, -1), new_moon(ut, 1)
        r = []
        for t in (a, b):
            s, _, ay = self.lon_sun_moon_aya(t)
            r.append(int(((s - ay) % 360) // 30))
        idx = r[1] if r[1] != r[0] else (r[1] + 1) % 12
        if self.cfg["month naming"] == "purnimanta" and self.angle("tithi", ut) >= 180:
            idx = (idx + 1) % 12
        return idx

    def day(self, d: date) -> dict:
        jd0 = gregorian_to_jd(d.year, d.month, d.day)
        rise = self.sunrise(jd0)
        crit = rise if self.cfg["critical instant"] == "sunrise" else jd0 - 5.5 / 24
        minute = lambda t: round(t * 1440) / 1440  # the printed table resolves minutes
        return {"jd0": jd0, "sunrise": minute(rise), "tithi_index": int(self.angle("tithi", crit) // 12), "month": self.month(crit),
                **{k: minute(self.first_end(k, crit)) for k in ("tithi", "nakshatra", "yoga")}}


def consistency(lib: Library, obs: dict) -> np.ndarray:
    """Configurations that reproduce one day's printed values within the frozen bounds."""
    alts, sts, insts, scales, ayas, crits, months = FACTORS.values()
    ok = np.ones(SHAPE, bool)
    jd0 = obs["jd0"]
    near = lambda ends, t, tau: np.min(np.abs(ends - t)) * 86400 <= tau
    if "tithi" in obs:
        for i, sc in enumerate(scales):
            if not near(lib.ends("tithi", ayas[0], sc, jd0 - 1.3, jd0 + 2.6), obs["tithi"], TAU_EVENT_S):
                ok[:, :, :, i] = False
    for kind in ("nakshatra", "yoga"):
        if kind in obs:
            for (i, sc), (j, ay) in itertools.product(enumerate(scales), enumerate(ayas)):
                if not near(lib.ends(kind, ay, sc, jd0 - 1.3, jd0 + 2.6), obs[kind], TAU_EVENT_S):
                    ok[:, :, :, i, j] = False
    for (a, alt), (s, st), (p, _) in itertools.product(enumerate(alts), enumerate(sts), enumerate(insts)):
        rise = lib.sunrise(float(alt[:-1]), st, p * 5.5 / 24, jd0)
        if abs(rise - obs["sunrise"]) * 86400 > TAU_SUN_S:
            ok[a, s, p] = False
            continue
        for c, crit in enumerate((rise, jd0 - 5.5 / 24)):
            for i, sc in enumerate(scales):
                el = float(lib.angle("tithi", ayas[0], sc, np.array(crit)))
                if min(el % 12, 12 - el % 12) > 0.05 and int((el % 360) // 12) != obs["tithi_index"]:  # skip cusps (about 6 min)
                    ok[a, s, p, i, :, c] = False
    if "month" in obs:
        for j, ay in enumerate(ayas):
            m, guard = lib.month(ay, "TT", jd0 + 0.02)
            if guard < 0.35:  # a label this close to a new moon or ingress carries no safe information
                continue
            krishna = float(lib.angle("tithi", ay, "TT", np.array(jd0 + 0.02))) % 360 >= 180
            full = abs(float(lib.angle("tithi", ay, "TT", np.array(jd0 + 0.02))) % 360 - 180) < 8
            for q, name in enumerate(months):
                if not full and (m + (name == "purnimanta" and krishna)) % 12 != obs["month"]:
                    ok[:, :, :, :, j, :, q] = False
    return ok


def total_loss(lib: Library, days: list[dict]) -> np.ndarray:
    """Forced-choice baselines need a score: summed squared standardized residuals plus label misses."""
    alts, sts, insts, scales, ayas, crits, months = FACTORS.values()
    loss = np.zeros(SHAPE)
    cap = lambda r, tau: min((r / tau) ** 2, 25.0)
    for obs in days:
        jd0 = obs["jd0"]
        dist = lambda ends, t: np.min(np.abs(ends - t)) * 86400
        for i, sc in enumerate(scales):
            loss[:, :, :, i] += cap(dist(lib.ends("tithi", ayas[0], sc, jd0 - 1.3, jd0 + 2.6), obs["tithi"]), TAU_EVENT_S)
            for j, ay in enumerate(ayas):
                for kind in ("nakshatra", "yoga"):
                    loss[:, :, :, i, j] += cap(dist(lib.ends(kind, ay, sc, jd0 - 1.3, jd0 + 2.6), obs[kind]), TAU_EVENT_S)
        for (a, alt), (s, st), (p, _) in itertools.product(enumerate(alts), enumerate(sts), enumerate(insts)):
            rise = lib.sunrise(float(alt[:-1]), st, p * 5.5 / 24, jd0)
            loss[a, s, p] += cap((rise - obs["sunrise"]) * 86400, TAU_SUN_S)
            for c, crit in enumerate((rise, jd0 - 5.5 / 24)):
                loss[a, s, p, :, :, c] += int((float(lib.angle("tithi", ayas[0], "TT", np.array(crit))) % 360) // 12) != obs["tithi_index"]
        krishna = float(lib.angle("tithi", ayas[0], "TT", np.array(jd0 + 0.02))) % 360 >= 180
        for j, ay in enumerate(ayas):
            m, _ = lib.month(ay, "TT", jd0 + 0.02)
            for q, name in enumerate(months):
                loss[:, :, :, :, j, :, q] += (m + (name == "purnimanta" and krishna)) % 12 != obs["month"]
    return loss


def forced(loss: np.ndarray) -> dict[str, tuple]:
    best = np.unravel_index(int(np.argmin(loss)), SHAPE)
    one = [(0,) * len(SHAPE)] + [tuple(v if a == ax else 0 for a in range(len(SHAPE))) for ax, size in enumerate(SHAPE) for v in range(1, size)]
    ofat = min(one, key=lambda c: loss[c])
    cur = (0,) * len(SHAPE)
    while True:  # steepest single-factor descent from the reference configuration
        nxt = min((cur[:ax] + (v,) + cur[ax + 1:] for ax, size in enumerate(SHAPE) for v in range(size)), key=lambda c: loss[c])
        if loss[nxt] >= loss[cur]:
            break
        cur = nxt
    return {"one factor at a time": ofat, "greedy descent": cur, "best fit, forced": tuple(int(b) for b in best)}


def main() -> None:
    rng = np.random.default_rng(SEED)
    lib = Library()
    names = list(FACTORS)
    horizons = (1, 3, 10, 30)
    stats = {n: {"cases": 0, "fully_identified": 0, "factor_reported": 0, "factor_wrong": 0, "empty": 0, "truth_excluded": 0, "consistent": []} for n in horizons}
    base = {n: {m: {"exact": 0, "factor_wrong": 0} for m in ("one factor at a time", "greedy descent", "best fit, forced")} for n in horizons}
    per_factor = {n: {f: 0 for f in names} for n in horizons}
    cases = []
    n_cases = 300
    for _ in range(n_cases):
        cfg = {f: str(rng.choice(v)) for f, v in FACTORS.items() if f != "solar position instant"} | {"solar position instant": "event"}
        start = date(2000, 1, 5) + timedelta(days=int(rng.integers(0, 10600)))
        dates = [start + timedelta(days=int(x)) for x in np.sort(rng.choice(365, 30, replace=False))]
        dates = [dates[i] for i in rng.permutation(30)]
        box = SwissBox(cfg)
        obs = [box.day(d) for d in dates]
        truth = tuple(FACTORS[f].index(cfg[f]) for f in names)
        ok = np.ones(SHAPE, bool)
        loss = np.zeros(SHAPE)
        done = 0
        row = {"config": cfg, "first_date": start.isoformat()}
        for n in horizons:
            for o in obs[done:n]:
                ok &= consistency(lib, o)
            loss += total_loss(lib, obs[done:n])
            done = n
            got = attribute(ok, FACTORS, REFERENCE)
            s = stats[n]
            s["cases"] += 1
            s["fully_identified"] += got.status == "identified"
            s["empty"] += got.n_consistent == 0
            s["truth_excluded"] += not ok[truth]
            s["factor_reported"] += len(got.identified)
            s["factor_wrong"] += sum(cfg[f] != v for f, v in got.identified.items())
            s["consistent"].append(got.n_consistent)
            for f in got.identified:
                per_factor[n][f] += 1
            for m, choice in forced(loss).items():
                base[n][m]["exact"] += choice == truth
                base[n][m]["factor_wrong"] += sum(a != b for a, b in zip(choice, truth))
            row[f"n{n}"] = {"status": got.status, "consistent": got.n_consistent}
        cases.append(row)

    # Programs outside the declared space: the honest answer is "no admissible explanation".
    outside = {n: {"empty": 0, "confident_full_explanation": 0} for n in horizons}
    kinds = ["Fagan-Bradley true", "Surya-siddhanta true", "Yukteshwar true", "station 0.5-2 deg off", "clock 3-10 min off"]
    n_out = 100
    for c in range(n_out):
        kind = kinds[c % len(kinds)]
        cfg = {f: str(rng.choice(v)) for f, v in FACTORS.items()} | {"solar position instant": "event"}
        station, clock = None, 0.0
        if kind.startswith("station"):
            la, lo = STATIONS[cfg["station"]]
            station = (la + float(rng.uniform(0.5, 2)) * rng.choice([-1, 1]), lo + float(rng.uniform(0.5, 2)) * rng.choice([-1, 1]))
        elif kind.startswith("clock"):
            clock = float(rng.uniform(3, 10)) * rng.choice([-1, 1]) / 1440
        else:
            cfg["ayanamsa"] = kind
        start = date(2000, 1, 5) + timedelta(days=int(rng.integers(0, 10600)))
        box = SwissBox(cfg, station)
        ok = np.ones(SHAPE, bool)
        obs = []
        for x in rng.permutation(365)[:30]:
            o = box.day(start + timedelta(days=int(x)))
            obs.append(o | {k: o[k] + clock for k in ELEMENTS})
        done = 0
        for n in horizons:
            for o in obs[done:n]:
                ok &= consistency(lib, o)
            done = n
            got = attribute(ok, FACTORS, REFERENCE)
            outside[n]["empty"] += got.n_consistent == 0
            outside[n]["confident_full_explanation"] += got.status == "identified"

    # IMD itself. Its documented conventions are: 47 arcmin, central station, variable true ayanamsa, amanta months, sunrise labels.
    imd = {}
    held = json.loads((ROOT / "data/golden_vectors/imd_1946_heldout.json").read_text(encoding="utf-8"))["daily"][:365]
    for n in (1, 3, 10, 30, 90, 365):
        ok = np.ones(SHAPE, bool)
        for d in [held[i] for i in np.random.default_rng(SEED).permutation(365)[:n]]:
            y, m, dd = map(int, d["gregorian_date"].split("-"))
            jd0 = gregorian_to_jd(y, m, dd)
            o = {"jd0": jd0, "sunrise": jd0 + (d["sunrise_ist_hours"] - 5.5) / 24, "tithi_index": d["tithi_index_at_sunrise"] - 1, "month": d["lunar_month_index"]}
            o |= {k: jd0 + (d[f"{k}_end_ist_hours"][0] - 5.5) / 24 for k in ("tithi", "nakshatra", "yoga") if d[f"{k}_end_ist_hours"]}
            ok &= consistency(lib, o)
        got = attribute(ok, FACTORS, REFERENCE)
        imd[n] = {"status": got.status, "n_consistent": got.n_consistent, "identified": got.identified, "undetermined": got.undetermined}

    k = len(FACTORS)
    out = {"n_configurations": int(np.prod(SHAPE)), "factors": FACTORS, "tau_event_s": TAU_EVENT_S, "tau_sunrise_s": TAU_SUN_S, "n_cases": n_cases,
           "identified_set": {n: {"factor_coverage": s["factor_reported"] / (k * n_cases), "factors_reported": s["factor_reported"], "factor_wrong": s["factor_wrong"],
                                  "fully_identified": s["fully_identified"], "truth_excluded": s["truth_excluded"], "empty": s["empty"],
                                  "median_consistent": float(np.median(s["consistent"])), "coverage_by_factor": {f: v / n_cases for f, v in per_factor[n].items()}}
                              for n, s in stats.items()},
           "forced_baselines": {n: {m: {"exact_configuration": v["exact"] / n_cases, "factor_error_rate": v["factor_wrong"] / (k * n_cases)} for m, v in b.items()} for n, b in base.items()},
           "outside_space": {"n_cases": n_out, "kinds": kinds, **{str(n): v for n, v in outside.items()}}, "imd_saka1946": imd, "cases": cases}
    (ROOT / "results/processed/e4_blackbox_attribution.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({a: b for a, b in out.items() if a not in ("cases", "factors")}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
