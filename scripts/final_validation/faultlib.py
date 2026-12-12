"""Corrected replay of the 13 defects. The historical script scripts/run_fault_study.py stays as it was; differences:

* zero_elongation_index and leap_second_frozen were listed there but never implemented, so their replay was the correct program.
* skip_judged_24h_later only dropped skipped elements; upstream could also invent one that ends after the next sunrise.
* The Kali-epoch probe inside the structural layer was evaluated at fixed dates near 3102 BCE and then counted for every
  day of Saka 1946. Here each layer sees only the outputs of the dates under test.
"""
from __future__ import annotations

import pickle

import numpy as np
from common import CACHE, ROOT
from run_fault_study import CENTRAL, ELEMENTS, REAL, TZ, Almanac, Ephemeris, compare, frozen_metamorphic, frozen_property, golden  # noqa: F401
from scipy.interpolate import CubicSpline

from beyond_panchanga.coordinates.sidereal import ayanamsa_deg
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time.scales import gregorian_to_jd, utc_to_tt_jd
from beyond_panchanga.verification.contracts import DAY_PIPELINE, check_day, check_transition

LAYERS = ["golden", "property", "metamorphic", "differential", "structural"]
BOUND = {"event": 14.113884419202805, "sunrise": 1.0, "event_printed": 40.0, "sunrise_printed": 45.0}  # frozen on Saka 1948
TT_MINUS_UTC_2026 = 69.184


def context():
    """DE440s, Astronomy Engine and ayanamsa splines over Saka 1946-1948."""
    path = CACHE / "fault_context.pkl"
    if path.exists():
        return pickle.loads(path.read_bytes())
    imd = ProfileRegistry(ROOT / "data/profiles").get("imd_pac_variable_ayanamsa_de440_v1")
    lo, hi = gregorian_to_jd(2024, 1, 20), gregorian_to_jd(2027, 5, 15)
    knots = np.arange(lo, hi, 0.5)
    ctx = (Ephemeris("skyfield_de440s", lo, hi), Ephemeris("astronomy_engine_vsop", lo, hi), CubicSpline(knots, [ayanamsa_deg(imd, float(t)) for t in knots]))
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pickle.dumps(ctx))
    return ctx


def ceil_index(angle_deg, step: float, count: int, fixed: bool):
    """Upstream a43773e8: ceil(phase / step), which is 0 at exactly 0; the fix appends `or count`."""
    i = np.ceil(np.asarray(angle_deg) % 360 / step).astype(int)
    return np.where(i == 0, count, i) if fixed else i


class Replay(Almanac):
    def longitudes(self, t):
        s, m, a = super().longitudes(t)
        if self.fault == "leap_second_frozen":
            u = np.asarray(t, float)
            real = np.array([(utc_to_tt_jd(float(x)) - float(x)) * 86400 for x in (u.min(), u.max())]).round(3)  # both ends agree unless a leap second lies between
            a = a + (self.aya(u + (TT_MINUS_UTC_2026 - real.mean()) / 86400) - self.aya(u))
        return s, m, a

    def _build(self):
        super()._build()
        if self.fault == "zero_elongation_index":
            for kind in ("tithi", "yoga"):
                step, count = ELEMENTS[kind]
                self.index[kind] = ceil_index(self.angle(kind, self.rise), step, count, fixed=False)
        if self.fault == "skip_judged_24h_later":
            for kind in ("tithi", "nakshatra", "yoga"):
                step, _ = ELEMENTS[kind]
                k0 = np.floor(self.angle(kind, self.rise) / step)
                jump = (np.floor(self.angle(kind, self.rise + 1) / step) - k0).astype(int)
                for d, ends in enumerate(self.ends[kind]):
                    if jump[d] >= 2 and len(ends) == 1:  # invented: the second ending lies after the next sunrise
                        x = ends[0] + 0.9
                        for _ in range(6):
                            x -= (self.angle(kind, x) - (k0[d] + 2) * step) / ((self.angle(kind, x + 0.01) - self.angle(kind, x - 0.01)) / 0.02)
                        self.ends[kind][d] = np.append(ends, x)


def structural_by_rule(a) -> dict[str, np.ndarray]:
    """The structural layer of run_fault_study.py, one flag array per rule, without the off-date Kali probe."""
    n = len(a.jd0)
    local = (a.rise - a.jd0 + TZ) * 24
    out = {"sunrise_before_noon": ~((0 <= local) & (local < 12)), "sunset_after_sunrise": a.set <= a.rise, "vara_range": (a.vara < 0) | (a.vara > 6), "month_range": (a.month < 1) | (a.month > 12)}
    step = np.zeros(n, bool)
    step[:-1] = a.vara[1:] != (a.vara[:-1] + 1) % 7
    out["vara_step"] = step
    for kind, (_, count) in ELEMENTS.items():
        out[f"{kind}_range"] = (a.index[kind] < 1) | (a.index[kind] > count)
        f = np.zeros(n, bool)
        f[:-1] = (a.index[kind][1:] - a.index[kind][:-1]) % count != np.array([len(v) for v in a.ends[kind]])[:-1]
        out[f"{kind}_step_equals_endings"] = f
    out["karana_inside_tithi"] = (a.index["karana"] + 1) // 2 != a.index["tithi"]
    jump = (a.month[1:] - a.month[:-1]) % 12
    turn = 16 if a.cfg["purnimanta"] else 1
    crossed = np.array([(turn - i) % 30 <= len(e) and (turn - i) % 30 > 0 for i, e in zip(a.index["tithi"], a.ends["tithi"])])
    f = np.zeros(n, bool)
    f[:-1] = (jump > 1) | ((jump == 1) & ~crossed[:-1])
    out["month_changes_at_syzygy"] = f
    k = a.kali_day(a.jd0)
    f = np.zeros(n, bool)
    f[:-1] = np.diff(k) != 1
    out["kali_day_step"] = f
    return out


def structural(a) -> np.ndarray:
    return np.any(list(structural_by_rule(a).values()), axis=0)


def records(a) -> list[dict]:
    """Printed representation of an almanac, as the output contract describes it."""
    nxt = np.append(a.rise[1:], a.rise[-1] + 1)
    angles = {k: np.asarray(a.angle(k, a.rise)) % 360 for k in ("tithi", "nakshatra", "yoga")} if getattr(a, "eph", None) is not None else {}
    k = a.kali_day(a.jd0)
    adhika = getattr(a, "adhika", np.zeros(len(a.jd0), bool))
    return [{"vara": int(a.vara[d]), "month": int(a.month[d]), "adhika": bool(adhika[d]), "kali_day": int(k[d]), "civil_start": float(a.jd0[d] - getattr(a, "tz", TZ)),
             "sunrise": float(a.rise[d]), "sunset": float(a.set[d]), "next_sunrise": float(nxt[d]),
             "ends": {kind: [float(x) for x in a.ends[kind][d]] for kind in ELEMENTS}, "angles": {n: float(v[d]) for n, v in angles.items()},
             **{kind: int(a.index[kind][d]) for kind in ELEMENTS}} for d in range(len(a.jd0))]


def strengthened_by_day(a) -> list[list[str]]:
    rec = records(a)
    bad = [check_day(r, DAY_PIPELINE) for r in rec]
    for d in range(len(rec) - 1):
        bad[d] += check_transition(rec[d], rec[d + 1], DAY_PIPELINE)
    return bad


def strengthened_property(a) -> np.ndarray:
    return frozen_property(a) | np.array([bool(b) for b in strengthened_by_day(a)])


def golden_applies(cfg: dict | None) -> bool:
    return not cfg
