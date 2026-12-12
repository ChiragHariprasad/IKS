"""Compare the Saura and Ardharatrika profiles with PANCANGA 3.14 (M. Yano and M. Fushimi), run unmodified.

Usage: python scripts/compare_pancanga.py PATH_TO_PANCANGA_3.14
Source: https://www.cc.kyoto-su.ac.jp/~yanom/sanskrit/pancanga/  (copyright of its authors, not redistributed here)

PANCANGA keeps the solar apogee at 77d17m and both epicycles at their mean size, and allows for the length of daylight
at sunrise. The comparison therefore has three steps: mean elements at equal elapsed time; true longitudes with our
profile and with our engine set to PANCANGA's three simplifications; and the calendar that results.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time.scales import wrap_180

ROOT = Path(__file__).resolve().parents[1]
SYSTEMS = {"saura_paksa_burgess_v1": "SuryaSiddhanta", "ardharatrike_paksa_v1": "InPancasiddhantika"}
JD_500, JD_1900 = 1903682.5, 2415020.5


def run(path: Path, system: str, jds: np.ndarray) -> np.ndarray:
    text = subprocess.run(["perl", str(ROOT / "scripts/pancanga_driver.pl"), path.as_posix(), system], check=True, capture_output=True, text=True,
                          input="".join(f"{j:.1f}\n" for j in jds)).stdout
    return np.array([[float(x) for x in line.split()] for line in text.splitlines()])


def arcsec(a, b) -> np.ndarray:
    return np.asarray(wrap_180(np.asarray(a) - np.asarray(b)), float) * 3600


def simplified(profile):
    """Our profile with PANCANGA's fixed apogee and mean epicycles."""
    p = profile.model_copy(deep=True)
    for field, value in {"sun_apogee_deg": 77 + 17 / 60, "sun_apogee_rev_per_kalpa": 0, "sun_epicycle_even_deg": 13 + 50 / 60, "sun_epicycle_odd_deg": 13 + 50 / 60,
                         "moon_epicycle_even_deg": 31 + 50 / 60, "moon_epicycle_odd_deg": 31 + 50 / 60, "correction_formula_type": "aryabhata_constant_epicycle"}.items():
        setattr(p.manda, field, getattr(p.manda, field).model_copy(update={"value": value}))
    return p


def lunations(sid, profile, t0: float, t1: float) -> list[tuple[float, int, bool, bool]]:
    """(elapsed days, month index, intercalary, suppressing) for each new moon, from the profile's own true longitudes."""
    epoch = float(profile.epoch.julian_date_epoch.value)
    state = lambda t: sid.compute_state(profile, epoch + t)
    out, t = [], t0
    step = 1577917828 / 53433336
    while t < t1:
        for _ in range(25):  # fixed-rate iteration; the rate error is under 15 per cent, so it contracts quickly
            t -= float(wrap_180(state(t).elongation_deg)) / 12.19
        out.append((t, int(state(t).sun_sidereal_lon_deg // 30)))
        t += step
    # The month takes its name from the first solar ingress in it, which is also the rule in calendar/assignment.py.
    return [(a[0], (a[1] + 1) % 12, b[1] == a[1], (b[1] - a[1]) % 12 == 2) for a, b in zip(out, out[1:])]


def main() -> None:
    path = Path(sys.argv[1]).resolve()
    reg, sid = ProfileRegistry(ROOT / "data/profiles"), get_engine("siddhanta_exact", ROOT)
    rng = np.random.default_rng(20261212)
    sample = np.sort(rng.integers(int(JD_500), int(JD_1900), 2000)) + 0.5
    out: dict = {"program": "PANCANGA 3.14 (Yano and Fushimi)", "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "n_random_days": len(sample), "span": "500-1900 CE", "systems": {}}
    for pid, system in SYSTEMS.items():
        p, theirs = reg.get(pid), run(path, system, sample)
        epoch, c, e, days = float(p.epoch.julian_date_epoch.value), p.constants, p.epoch, p.constants.civil_days_in_period.value
        simple = simplified(p)
        mean = {k: [] for k in ("sun", "moon", "moon_apogee", "moon_node")}
        true = {"profile": [], "same_rules": []}
        same_tithi = {"profile": 0, "same_rules": 0}
        for row in theirs:
            t = Fraction(row[1]).limit_denominator(10**10)
            for k, init, rev, col in (("sun", e.initial_sun_deg, c.sun_revolutions, 2), ("moon", e.initial_moon_deg, c.moon_revolutions, 3), ("moon_apogee", e.initial_moon_apogee_deg, c.moon_apogee_revolutions, 4), ("moon_node", e.initial_moon_node_deg, c.moon_node_revolutions, 5)):
                mean[k].append(arcsec(sid._mean_lon_deg(init.value, rev.value, days, t), row[col]))
            for name, prof in (("profile", p), ("same_rules", simple)):
                s = sid.compute_state(prof, epoch + row[1])
                true[name].append((arcsec(s.sun_sidereal_lon_deg, row[6]), arcsec(s.moon_sidereal_lon_deg, row[7])))
                same_tithi[name] += int(s.elongation_deg // 12) == int(row[8])
        r = {"mean_element_max_arcsec": {k: float(np.max(np.abs(v))) for k, v in mean.items()}, "true_longitude": {}}
        for name, v in true.items():
            a = np.abs(np.array(v))
            r["true_longitude"][name] = {"sun_max_arcsec": float(a[:, 0].max()), "moon_max_arcsec": float(a[:, 1].max()), "sun_rms_arcsec": float(np.sqrt((a[:, 0] ** 2).mean())), "moon_rms_arcsec": float(np.sqrt((a[:, 1] ** 2).mean())),
                                         "tithi_agreement_same_instant": same_tithi[name] / len(theirs)}
        # Calendar: every lunation from 500 to 1900, read off PANCANGA on the day after mid-month.
        ours = {name: lunations(sid, prof, JD_500 - epoch, JD_1900 - epoch) for name, prof in (("profile", p), ("same_rules", simple))}
        mids = np.round(np.array([x[0] for x in ours["profile"]]) + 14.0) + 588465.5
        cal = run(path, system, mids)
        r["calendar"] = {"lunations": len(cal)}
        for name, lun in ours.items():
            month = np.array([x[1] for x in lun])
            leap = np.array([x[2] for x in lun])
            r["calendar"][name] = {"month_name_agreement": float(np.mean(month == cal[:, 10])), "intercalary_ours": int(leap.sum()), "two_ingress_months": int(sum(x[3] for x in lun)), "intercalary_pancanga": int(cal[:, 9].sum()), "intercalary_in_both": int((leap & (cal[:, 9] == 1)).sum()),
                                   "different_lunations": int(((leap != (cal[:, 9] == 1)) | (month != cal[:, 10])).sum())}
        out["systems"][pid] = r
    # A wrong system must be told apart, otherwise the agreement would say little.
    p, theirs = reg.get("ardharatrike_paksa_v1"), run(path, "SuryaSiddhanta", sample)
    e, c = p.epoch, p.constants
    out["cross_check_ardharatrika_profile_vs_surya_mode_max_arcsec"] = {
        k: float(max(abs(arcsec(sid._mean_lon_deg(i, v, c.civil_days_in_period.value, Fraction(r[1]).limit_denominator(10**10)), r[col])) for r in theirs))
        for k, i, v, col in (("sun", 0.0, c.sun_revolutions.value, 2), ("moon", 0.0, c.moon_revolutions.value, 3), ("moon_apogee", e.initial_moon_apogee_deg.value, c.moon_apogee_revolutions.value, 4))}
    (ROOT / "results/processed/e1_pancanga.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
