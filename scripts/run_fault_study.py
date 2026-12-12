"""Defect study with an independent reference engine and defects published by other projects.

System under test: day-level Panchanga for the IMD central station over Saka 1946, DE440s longitudes.
Layers
  golden        IMD's printed Saka 1946 values (|time| within bounds frozen on Saka 1948, labels equal)
  property      range and rate checks that existed in this repository before the defect corpus was collected
  metamorphic   relations MR-1..MR-5, also frozen before the corpus was collected
  differential  Astronomy Engine (VSOP87 + ILE) as reference; bounds frozen on Saka 1948
  structural    day-to-day consistency rules written after reading the corpus, so its score is a development score
A suite is 12 random civil days; detection probability follows from the share of days a layer flags.
"""
from __future__ import annotations

import itertools
import json
from math import comb
from pathlib import Path

import erfa
import numpy as np
from scipy.interpolate import CubicSpline

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.coordinates.sidereal import ayanamsa_deg
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time.scales import gregorian_to_jd

ROOT = Path(__file__).resolve().parents[1]
SUITE = 12
TZ = 5.5 / 24
CENTRAL = (23 + 11 / 60, 82.5)
ELEMENTS = {"tithi": (12.0, 30), "nakshatra": (360 / 27, 27), "yoga": (360 / 27, 27), "karana": (6.0, 60)}

# id: (origin, commit, what was wrong)
REAL = {
    "vara_offset": ("webresh/drik-panchanga", "ad6c4f89", "weekday formula returns 7 for day 0"),
    "month_modulo": ("webresh/drik-panchanga", "ad6c4f89", "month 12 reported as 0"),
    "sunrise_from_0h_ut": ("webresh/drik-panchanga", "77f84a8e", "sunrise searched from 0h UT, not local midnight"),
    "skipped_limb_missed": ("webresh/drik-panchanga", "77f84a8e", "only the first ending of a day is reported"),
    "karana_local_clock": ("bdsatish/drik-panchanga", "e201c26f", "Karana taken at the local-clock Julian Date used as UT"),
    "skip_judged_24h_later": ("bdsatish/drik-panchanga", "144f5d16", "skipped element judged 24 h after sunrise, not at next sunrise"),
    "purnimanta_by_full_moon": ("bdsatish/drik-panchanga", "7763a221", "Purnimanta month named from full-moon rasi"),
    "zero_elongation_index": ("bdsatish/drik-panchanga", "a43773e8", "index 0 when the elongation is exactly 0"),
    "truncated_kali_day": ("bdsatish/drik-panchanga", "b826fb26", "truncation instead of floor before the Kali epoch"),
    "no_solar_aberration": ("surendrajat/panchang", "cd959562", "Tithi and Karana use elongation without solar aberration"),
    "ayanamsa_base_low": ("surendrajat/panchang", "ed3e4925", "Lahiri J2000 value 132 arcsec too small"),
    "leap_second_frozen": ("this repository", "2026-12-12", "TT-UTC of 2026 applied to the ayanamsa at every epoch"),
    "root_rtol_scaled": ("this repository", "2026-12-12", "root tolerance multiplied by the Julian Date (about 5 ms)"),
}


class Ephemeris:
    """Tropical longitudes of one engine as UT splines, plus the equation of time and declination they imply."""

    def __init__(self, engine_id: str, lo: float, hi: float) -> None:
        eng = get_engine(engine_id, ROOT)
        prof = ProfileRegistry(ROOT / "data/profiles").get("modern_de440_sayana_v1")
        t = np.arange(lo, hi, 0.125)
        st = [eng.compute_state(prof, float(x)) for x in t]
        unwrap = lambda v: np.degrees(np.unwrap(np.radians(v)))
        self.sun = CubicSpline(t, unwrap([s.sun_tropical_lon_deg for s in st]))
        self.moon = CubicSpline(t, unwrap([s.moon_tropical_lon_deg for s in st]))

    def eot_dec(self, t):
        eps = erfa.obl06(2400000.5, np.asarray(t) - 2400000.5) + erfa.nut06a(2400000.5, np.asarray(t) - 2400000.5)[1]
        lon = np.radians(self.sun(t))
        ra = np.degrees(np.arctan2(np.cos(eps) * np.sin(lon), np.cos(lon)))
        dec = np.arcsin(np.sin(eps) * np.sin(lon))
        gast = np.degrees(erfa.gst06a(2400000.5, np.asarray(t) - 2400000.5, 2400000.5, np.asarray(t) + 69.184 / 86400 - 2400000.5))
        eot = (gast - ra - ((np.asarray(t) - 0.5) % 1) * 360 + 360) % 360 - 180
        return eot / 360, dec


class Almanac:
    """One year of day-level output. `fault` selects a published defect; `shift` applies a sized perturbation."""

    def __init__(self, eph, aya, jd0, cfg=None, fault=None, shift=None, vara0=3) -> None:
        self.eph, self.aya, self.jd0, self.fault, self.vara0 = eph, aya, jd0, fault, vara0
        self.cfg = {"alt": -47.0, "station": CENTRAL, "purnimanta": False, "extra_aya": 0.0} | (cfg or {})
        self.s = {"clock_s": 0.0, "moon_as": 0.0, "sun_as": 0.0, "aya_as": 0.0, "alt_arcmin": 0.0, "lon_arcmin": 0.0, "lat_arcmin": 0.0} | (shift or {})
        self._build()

    def longitudes(self, t):
        u = np.asarray(t) + self.s["clock_s"] / 86400
        a = self.aya(u) + self.cfg["extra_aya"] + self.s["aya_as"] / 3600 - (132 / 3600 if self.fault == "ayanamsa_base_low" else 0)
        return self.eph.sun(u) + self.s["sun_as"] / 3600, self.eph.moon(u) + self.s["moon_as"] / 3600, a

    def angle(self, kind, t):
        s, m, a = self.longitudes(t)
        if kind in ("tithi", "karana"):
            return m - s - (20.5 / 3600 if self.fault == "no_solar_aberration" else 0)
        return m - a if kind == "nakshatra" else m + s - 2 * a

    def horizon(self, sign, station=None):
        lat, lon = station or self.cfg["station"]
        lat, lon = np.radians(lat + self.s["lat_arcmin"] / 60), lon + self.s["lon_arcmin"] / 60
        alt = np.radians((self.cfg["alt"] + self.s["alt_arcmin"]) / 60)
        mid = self.jd0 + 0.5 - lon / 360
        t = mid + sign * 0.25
        for _ in range(4):
            e, d = self.eph.eot_dec(t)
            t = mid - e + sign * np.degrees(np.arccos((np.sin(alt) - np.sin(lat) * np.sin(d)) / (np.cos(lat) * np.cos(d)))) / 360
        if self.fault == "sunrise_from_0h_ut" and sign < 0:
            t = np.where(t < self.jd0, np.append(t[1:], t[-1] + 1), t)  # the search starts too late and finds tomorrow's sunrise
        return t

    def _build(self):
        n = len(self.jd0)
        self.vara = np.array([(self.vara0 + k) % 7 for k in range(n)])
        if self.fault == "vara_offset":
            self.vara = np.where(self.vara == 6, 7, self.vara)  # Sunday, index 6 here, came out as 7 instead of 0
        self.rise, self.set = self.horizon(-1), self.horizon(1)
        nxt = np.append(self.rise[1:], self.rise[-1] + 1)
        self.index, self.ends = {}, {}
        for kind, (step, count) in ELEMENTS.items():
            late = TZ if self.fault == "karana_local_clock" and kind == "karana" else 0.0
            at = self.rise + late
            v = self.angle(kind, at)
            raw = np.floor(v / step).astype(int)
            self.index[kind] = raw % count + 1
            grid = np.arange(self.jd0[0] - 1, self.jd0[-1] + 3, 1 / 12)
            g = self.angle(kind, grid)
            k = np.arange(np.ceil(g[0] / step), np.floor(g[-1] / step) + 1) * step
            x = np.interp(k, g, grid)
            for _ in range(4):
                x = x - (self.angle(kind, x) - k) / ((self.angle(kind, x + 0.01) - self.angle(kind, x - 0.01)) / 0.02)
            if self.fault == "root_rtol_scaled":
                x = x + 5.2e-3 / 86400
            lists = [x[(x > a) & (x <= b)] for a, b in zip(at, nxt + late)]
            if self.fault == "skipped_limb_missed" and kind != "karana":
                lists = [v[:1] for v in lists]
            if self.fault == "skip_judged_24h_later":
                jumped = (np.floor(self.angle(kind, self.rise + 1) / step) - raw).astype(int)
                lists = [v[:1] if len(v) > 1 and j < 2 and kind != "karana" else v for v, j in zip(lists, jumped)]
            self.ends[kind] = lists
        # Lunar months from new moons and solar ingresses.
        grid = np.arange(self.jd0[0] - 40, self.jd0[-1] + 40, 0.25)
        el = self.angle("tithi", grid)
        sid = lambda t: self.longitudes(t)[0] - self.longitudes(t)[2]
        cross = lambda off: np.interp(np.arange(np.ceil((el[0] - off) / 360), np.floor((el[-1] - off) / 360) + 1) * 360 + off, el, grid)
        new, full = cross(0.0), cross(180.0)
        j = np.searchsorted(new, self.rise) - 1
        r0, r1 = np.floor(sid(new[j]) / 30).astype(int), np.floor(sid(new[j + 1]) / 30).astype(int)
        self.adhika = r0 == r1
        month = np.where(self.adhika, (r1 + 1) % 12, r1 % 12) + 1
        dark = self.index["tithi"] > 15
        if self.cfg["purnimanta"]:
            if self.fault == "purnimanta_by_full_moon":
                jf = np.searchsorted(full, self.rise) - 1
                rasi = np.floor(sid(full[jf]) / 30).astype(int) % 12 + 1
                month = np.where((rasi == 10) & (self.index["tithi"] >= 15), 1, rasi + 2)
                month = np.where(month > 12, month % 12, month)
            else:
                month = np.where(dark & ~self.adhika, month % 12 + 1, month)
        if self.fault == "month_modulo":
            month = month % 12
        self.month = month

    def kali_day(self, jd):
        x = np.asarray(jd) - 588465.5
        return np.trunc(x).astype(int) if self.fault == "truncated_kali_day" else np.floor(x).astype(int)


def compare(a: Almanac, b: Almanac, bound: dict[str, float]) -> np.ndarray:
    """Days on which two almanacs differ by more than the frozen bounds (cusp days with different lists count as differing)."""
    bad = np.abs(a.rise - b.rise) * 86400 > bound["sunrise"]
    bad |= np.abs(a.set - b.set) * 86400 > bound["sunrise"]
    bad |= (a.vara != b.vara) | (a.month != b.month)
    for kind in ELEMENTS:
        bad |= a.index[kind] != b.index[kind]
        for d, (x, y) in enumerate(zip(a.ends[kind], b.ends[kind])):
            bad[d] |= len(x) != len(y) or bool(len(x) and np.max(np.abs(x - y)) * 86400 > bound["event"])
    return bad


def golden(a: Almanac, days: list[dict], bound: dict[str, float]) -> np.ndarray:
    bad = np.zeros(len(days), bool)
    for d, rec in enumerate(days):
        ist = lambda t: (t - a.jd0[d] + TZ) * 24
        bad[d] |= abs(ist(a.rise[d]) - rec["sunrise_ist_hours"]) * 3600 > bound["sunrise_printed"]
        bad[d] |= abs(ist(a.set[d]) - rec["sunset_ist_hours"]) * 3600 > bound["sunrise_printed"]
        bad[d] |= a.vara[d] != rec["vara_index"] or a.index["tithi"][d] != rec["tithi_index_at_sunrise"]
        if not a.cfg["purnimanta"]:
            bad[d] |= a.month[d] != rec["lunar_month_index"] + 1
        for kind in ELEMENTS:
            x, y = ist(np.array(a.ends[kind][d])), np.array(rec[f"{kind}_end_ist_hours"])
            if kind == "karana":  # IMD prints the Karanas that end before the Tithi list closes, so compare what is printed
                bad[d] |= bool(len(y)) and (not len(x) or max(np.min(np.abs(x - v)) for v in y) * 3600 > bound["event_printed"])
            else:
                bad[d] |= len(x) != len(y) or bool(len(x) and np.max(np.abs(x - y)) * 3600 > bound["event_printed"])
    return bad


def frozen_property(a: Almanac) -> np.ndarray:
    noon = a.jd0 + 0.5
    s0, m0, ay = a.longitudes(noon)
    rate = a.longitudes(noon + 1 / 24)[0] - s0
    el, moon = a.angle("tithi", noon) % 360, (m0 - ay) % 360
    return ~((0 <= el) & (el < 360) & (0 <= moon) & (moon < 360) & (0.02 < rate) & (rate < 0.06))


def frozen_metamorphic(a: Almanac, make) -> np.ndarray:
    noon = a.jd0 + 0.5
    twin = make({"extra_aya": a.cfg["extra_aya"] + 1.0})
    bad = np.abs(a.angle("tithi", noon) - twin.angle("tithi", noon)) > 1e-9  # MR-1
    bad |= np.abs(a.angle("nakshatra", noon) - twin.angle("nakshatra", noon) - 1) > 1e-6  # MR-2
    bad |= np.abs(a.angle("yoga", noon) - twin.angle("yoga", noon) - 2) > 1e-6
    step = a.angle("tithi", noon + 1 / 24) - a.angle("tithi", noon)  # MR-3
    bad |= ~((0.05 < step) & (step < 2.0))
    lat, lon = a.cfg["station"]
    east = make({"station": (lat, lon + 5)})
    bad |= np.abs((a.rise - east.rise) * 1440 - 20) > 0.5  # MR-4
    bad[:-7] |= a.vara[:-7] != a.vara[7:]  # MR-5
    return bad


def structural(a: Almanac) -> np.ndarray:

    local = (a.rise - a.jd0 + TZ) * 24
    bad = ~((0 <= local) & (local < 12)) | (a.set <= a.rise)
    bad |= (a.vara < 0) | (a.vara > 6) | (a.month < 1) | (a.month > 12)
    bad[:-1] |= a.vara[1:] != (a.vara[:-1] + 1) % 7
    for kind, (_, count) in ELEMENTS.items():
        bad |= (a.index[kind] < 1) | (a.index[kind] > count)
        bad[:-1] |= (a.index[kind][1:] - a.index[kind][:-1]) % count != np.array([len(v) for v in a.ends[kind]])[:-1]
    bad |= (a.index["karana"] + 1) // 2 != a.index["tithi"]
    step = (a.month[1:] - a.month[:-1]) % 12
    turn = 16 if a.cfg["purnimanta"] else 1
    crossed = np.array([(turn - i) % 30 <= len(e) and (turn - i) % 30 > 0 for i, e in zip(a.index["tithi"], a.ends["tithi"])])
    bad[:-1] |= (step > 1) | ((step == 1) & ~crossed[:-1])
    probe = 588465.5 + np.arange(-3, 4) + 0.3
    if np.any(np.diff(a.kali_day(probe)) != 1):
        bad |= True
    return bad


def detection(flags: np.ndarray) -> float:
    n, k = len(flags), int(flags.sum())
    return 1 - comb(n - k, SUITE) / comb(n, SUITE)


def day_features(a: Almanac) -> list[set[str]]:
    """Properties of a day that calendar rules branch on, read from the almanac itself and not from any defect."""
    n, out = len(a.jd0), []
    for d in range(n):
        f = {f"weekday {a.vara[d]}", f"month {a.month[d]}", "dark half" if a.index["tithi"][d] > 15 else "bright half"}
        f.add("sunrise before 0h UT" if a.rise[d] < a.jd0[d] else "sunrise after 0h UT")
        for kind in ("tithi", "nakshatra", "yoga"):
            if len(a.ends[kind][d]) != 1:
                f.add(f"{kind} {'skipped' if len(a.ends[kind][d]) == 2 else 'repeated'}")
        out.append(f)
    return out


def covering_suites(features: list[set[str]], size: int, count: int, rng: np.random.Generator, max_tries: int = 200_000) -> tuple[np.ndarray, float]:
    """Random suites of `size` days that together show every feature; also returns the share of greedy tries that fit."""
    names = sorted(set().union(*features))
    has = np.array([[f in day for f in names] for day in features])
    suites, tries = [], 0
    while len(suites) < count and tries < max_tries:
        tries += 1
        missing, chosen = np.ones(len(names), bool), []
        while missing.any() and len(chosen) < size:
            gain = has[:, missing].sum(axis=1) + rng.random(len(has)) * 0.9  # ties are broken at random
            chosen.append(int(np.argmax(gain)))
            missing &= ~has[chosen[-1]]
        if missing.any():
            continue
        rest = [int(d) for d in rng.permutation(len(has)) if d not in chosen][: size - len(chosen)]
        suites.append(chosen + rest)
    return np.array(suites, dtype=int).reshape(-1, size), len(suites) / tries


def main() -> None:
    imd = ProfileRegistry(ROOT / "data/profiles").get("imd_pac_variable_ayanamsa_de440_v1")
    lo, hi = gregorian_to_jd(2024, 1, 20), gregorian_to_jd(2027, 5, 15)
    knots = np.arange(lo, hi, 0.5)
    aya = CubicSpline(knots, [ayanamsa_deg(imd, float(t)) for t in knots])
    de, ae = Ephemeris("skyfield_de440s", lo, hi), Ephemeris("astronomy_engine_vsop", lo, hi)
    dev = gregorian_to_jd(2026, 3, 22) + np.arange(365)
    held = gregorian_to_jd(2024, 3, 21) + np.arange(365)
    days = json.loads((ROOT / "data/golden_vectors/imd_1946_heldout.json").read_text(encoding="utf-8"))["daily"][:365]

    # Bounds are set on Saka 1948 only: largest DE440s - Astronomy Engine difference, plus 25 per cent.
    a, b = Almanac(de, aya, dev, vara0=6), Almanac(ae, aya, dev, vara0=6)
    ev = max(np.max(np.abs(x - y)) for k in ELEMENTS for x, y in zip(a.ends[k], b.ends[k]) if len(x) == len(y) and len(x)) * 86400
    sr = max(np.max(np.abs(a.rise - b.rise)), np.max(np.abs(a.set - b.set))) * 86400
    bound = {"event": 1.25 * ev, "sunrise": max(1.25 * sr, 1.0), "event_printed": 40.0, "sunrise_printed": 45.0}

    def flags(cfg=None, fault=None, shift=None, reference_cfg=None):
        make = lambda extra: Almanac(de, aya, held, (cfg or {}) | extra, fault, shift)
        sut = make({})
        ref = Almanac(ae, aya, held, cfg if reference_cfg is None else reference_cfg)
        default = not cfg
        return {"golden": golden(sut, days, bound) if default else np.zeros(365, bool), "property": frozen_property(sut),
                "metamorphic": frozen_metamorphic(sut, make), "differential": compare(sut, ref, bound), "structural": structural(sut)}

    out: dict = {"suite_days": SUITE, "bounds_s": bound, "saka1948_max_engine_difference_s": {"event": float(ev), "sunrise": float(sr)}}
    layers = ["golden", "property", "metamorphic", "differential", "structural"]
    clean = flags()
    out["clean_year_flagged_days"] = {k: int(v.sum()) for k, v in clean.items()}

    rows, table = {}, {}
    for fid, (origin, commit, text) in REAL.items():
        cfg = {"purnimanta": True} if fid == "purnimanta_by_full_moon" else None
        f = flags(cfg, fid)
        base = flags(cfg)
        f = {k: f[k] & ~base[k] for k in layers}  # a flag also raised by the correct program is not a detection
        rows[fid] = f
        table[fid] = {"origin": origin, "commit": commit, "defect": text, "flagged_days": {k: int(f[k].sum()) for k in layers},
                      "detection_probability": {k: detection(f[k]) for k in layers}}
    out["real_defects"] = table

    subsets = {}
    for r in range(1, 6):
        for c in itertools.combinations(layers, r):
            p = [detection(np.any([rows[f][k] for k in c], axis=0)) for f in REAL]
            subsets["+".join(c)] = {"expected_detected": float(np.sum(p)), "always_or_mostly_detected": int(np.sum(np.array(p) >= 0.95)), "never_detected": int(np.sum(np.array(p) == 0))}
    out["layer_subsets"] = subsets

    # Same budget of 12 days, but chosen so that the suite shows every case that the calendar rules distinguish.
    features = day_features(Almanac(de, aya, held))
    suites, fit = covering_suites(features, SUITE, 2000, np.random.default_rng(20261212))
    any_layer = {f: np.any([rows[f][k] for k in layers], axis=0) for f in REAL}
    no_rules = {f: np.any([rows[f][k] for k in layers if k != "structural"], axis=0) for f in REAL}
    cover = {f: float(np.mean(any_layer[f][suites].any(axis=1))) for f in REAL}
    cover_plain = {f: float(np.mean(no_rules[f][suites].any(axis=1))) for f in REAL}
    out["covering_suites"] = {
        "features": sorted(set().union(*features)), "suites": len(suites), "greedy_success_share": fit, "detection_probability": cover, "detection_probability_without_structural": cover_plain,
        "expected_detected": sum(cover.values()), "reliably_detected": sum(v >= 0.95 for v in cover.values()),
        "expected_detected_without_structural": sum(cover_plain.values()), "reliably_detected_without_structural": sum(v >= 0.95 for v in cover_plain.values())}
    out["n_real_defects"] = len(REAL)

    # How large must an error be before a 12-day suite notices it with 95 % probability?
    sizes = {"clock_s": np.geomspace(0.5, 4000, 40), "moon_as": np.geomspace(0.5, 4000, 40), "sun_as": np.geomspace(0.5, 4000, 40), "aya_as": np.geomspace(0.5, 4000, 40),
             "alt_arcmin": np.geomspace(0.1, 120, 30), "lon_arcmin": np.geomspace(0.1, 120, 30), "lat_arcmin": np.geomspace(0.1, 300, 30)}
    out["smallest_detected_error"] = {}
    for name, grid in sizes.items():
        found = {k: None for k in layers}
        for size in grid:
            f = flags(shift={name: float(size)})
            for k in layers:
                if found[k] is None and detection(f[k] & ~clean[k]) >= 0.95:
                    found[k] = float(size)
            if found["golden"] and found["differential"]:
                break
        out["smallest_detected_error"][name] = found

    # Legitimate variants, with and without aligning the reference to the declared conventions.
    rng = np.random.default_rng(20261212)
    n_var, fp = 100, {"aligned": 0.0, "not_aligned": 0.0, "aligned_flagged_days": 0}
    offsets = [0.0, (22.4107910 - 23.8570923), (23.7602400 - 23.8570923), -24.2]
    for _ in range(n_var):
        cfg = {"alt": float(rng.choice([-47, -50, -34, -16, 0])), "purnimanta": bool(rng.integers(2)), "extra_aya": float(rng.choice(offsets)),
               "station": [CENTRAL, (28.65, 77.2167), (13.0667, 80.25), (22.5833, 88.3833), (18.9667, 72.8333)][int(rng.integers(5))]}
        if cfg == {"alt": -47.0, "purnimanta": False, "extra_aya": 0.0, "station": CENTRAL}:
            cfg["alt"] = -50.0
        sut = Almanac(de, aya, held, cfg)
        own = [frozen_property(sut), frozen_metamorphic(sut, lambda e, c=cfg: Almanac(de, aya, held, c | e)), structural(sut)]
        with_gate = np.any(own + [compare(sut, Almanac(ae, aya, held, cfg), bound)], axis=0)
        without = np.any(own + [compare(sut, Almanac(ae, aya, held), bound)], axis=0)
        fp["aligned"] += detection(with_gate)
        fp["not_aligned"] += detection(without)
        fp["aligned_flagged_days"] += int(with_gate.sum())
    out["legitimate_variants"] = {"n": n_var, "expected_false_alarm_rate_aligned": fp["aligned"] / n_var,
                                  "expected_false_alarm_rate_not_aligned": fp["not_aligned"] / n_var, "flagged_day_share_aligned": fp["aligned_flagged_days"] / (n_var * 365)}

    (ROOT / "results/processed/e3_real_defects.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "layer_subsets"}, indent=1))
    for k, v in subsets.items():
        print(f"{k:60} {v}")


if __name__ == "__main__":
    main()
