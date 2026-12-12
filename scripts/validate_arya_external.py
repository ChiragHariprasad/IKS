"""External checks of the Arya and Ardharatrika profiles against published tables that do not come from this project.

1. Mean positions at the end of Kali year 3600 (noon, 21 March 499), printed for both systems of Aryabhata in the
   introduction to Shukla and Sarma's critical edition (1976) and derived again by Duke (2008).
2. The Moon sentences (candravakyas) of Vararuci: the true Moon on successive days after it passes its apogee, as an
   old mnemonic table in arcminutes. The 30 values printed by Pai (Indian J. Hist. Sci. 60, 2025, Table 2) are used.
3. The Khandakhadyaka in Sengupta's translation (1934): Brahmagupta's tabulated equations of Sun and Moon (I.16-17)
   and Prthudaka's worked example, 72715 days after the epoch of the text (pp. 10-16).
"""
from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

import numpy as np

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time.scales import wrap_180

ROOT = Path(__file__).resolve().parents[1]
KALI_3600 = {"sun": (0, 0), "moon": (280, 48), "moon_apogee": (35, 42), "moon_node": (352, 12)}  # degrees, minutes
VAKYAS = {1: (0, 12, 3), 2: (0, 24, 9), 3: (1, 6, 22), 4: (1, 18, 44), 5: (2, 1, 19), 6: (2, 14, 9), 7: (2, 27, 13), 8: (3, 10, 33), 9: (3, 24, 9),
          10: (4, 7, 58), 11: (4, 21, 58), 118: (3, 19, 54), 119: (4, 3, 26), 120: (4, 17, 12), 121: (5, 1, 11), 122: (5, 15, 19), 123: (5, 29, 34),
          124: (6, 13, 52), 237: (8, 5, 46), 238: (8, 19, 46), 239: (9, 3, 35), 240: (9, 17, 11), 241: (10, 0, 31), 242: (10, 13, 35), 243: (10, 26, 25),
          244: (11, 9, 0), 245: (11, 21, 22), 246: (0, 3, 35), 247: (0, 15, 41), 248: (0, 27, 44)}

# Khandakhadyaka: equations in arcminutes at mean anomalies of 15, 30, ..., 90 degrees.
KKH_EQUATIONS = {"sun": (35, 67, 95, 116, 129, 134), "moon": (77, 148, 209, 256, 286, 296)}
KKH_EPOCH_DAYS, KKH_EXAMPLE_DAYS = 1375565, 72715  # days from the Kali epoch to the text's epoch, and on to the example
KKH_EXAMPLE = {"sun": (0, 28, 38, 16), "moon": (5, 17, 37, 31), "moon_apogee": (4, 8, 55, 56), "moon_node": (4, 7, 7, 2)}


def vakya_residuals(sid, p) -> np.ndarray:
    """Profile minus printed value, in arcminutes, with the Moon at its apogee on day 0."""
    c, m, days = p.constants, p.manda, p.constants.civil_days_in_period.value
    out = []
    for day, (s, d, minute) in VAKYAS.items():
        moon = sid._mean_lon_deg(0.0, c.moon_revolutions.value, days, Fraction(day))
        apogee = sid._mean_lon_deg(0.0, c.moon_apogee_revolutions.value, days, Fraction(day))
        true = moon + sid._manda_equation_deg(moon, apogee, m.moon_epicycle_even_deg.value, m.moon_epicycle_odd_deg.value, m.correction_formula_type.value, m.sine_method.value)
        out.append(float(wrap_180(true - (30 * s + d + minute / 60))) * 60)
    return np.array(out)


def main() -> None:
    reg, sid = ProfileRegistry(ROOT / "data/profiles"), get_engine("siddhanta_exact", ROOT)
    out: dict = {"kali_3600_arcsec": {}, "vakyas_arcmin": {}, "n_vakyas": len(VAKYAS)}
    for pid in ("arya_paksa_commentary_v1", "ardharatrike_paksa_v1", "saura_paksa_burgess_v1"):
        p = reg.get(pid)
        c, e, days = p.constants, p.epoch, p.constants.civil_days_in_period.value
        # 3600 solar years after the Kali epoch; the noon of 21 March 499 for both of Aryabhata's systems.
        t = Fraction(days, 1200)
        fields = {"sun": (e.initial_sun_deg, c.sun_revolutions), "moon": (e.initial_moon_deg, c.moon_revolutions),
                  "moon_apogee": (e.initial_moon_apogee_deg, c.moon_apogee_revolutions), "moon_node": (e.initial_moon_node_deg, c.moon_node_revolutions)}
        out["kali_3600_arcsec"][pid] = {k: float(wrap_180(sid._mean_lon_deg(i.value, r.value, days, t) - (KALI_3600[k][0] + KALI_3600[k][1] / 60))) * 3600 for k, (i, r) in fields.items()}
        out["kali_3600_arcsec"][pid]["instant_jd"] = float(Fraction(e.julian_date_epoch.value).limit_denominator(10**9) + t)
        r = vakya_residuals(sid, p)
        out["vakyas_arcmin"][pid] = {"max_abs": float(np.abs(r).max()), "mean": float(r.mean()), "rms": float(np.sqrt((r**2).mean())), "equal_after_rounding": int((np.abs(r) <= 0.5).sum()), "within_1_arcmin": int((np.abs(r) <= 1.0).sum())}
    p = reg.get("ardharatrike_paksa_v1")
    c, e, days = p.constants, p.epoch, p.constants.civil_days_in_period.value
    t = Fraction(KKH_EPOCH_DAYS + KKH_EXAMPLE_DAYS)
    ours = {"sun": (e.initial_sun_deg, c.sun_revolutions), "moon": (e.initial_moon_deg, c.moon_revolutions), "moon_apogee": (e.initial_moon_apogee_deg, c.moon_apogee_revolutions), "moon_node": (e.initial_moon_node_deg, c.moon_node_revolutions)}
    out["khandakhadyaka_example_arcsec"] = {}
    for k, (i, r) in ours.items():
        s, d, mi, se = KKH_EXAMPLE[k]
        out["khandakhadyaka_example_arcsec"][k] = float(wrap_180(sid._mean_lon_deg(i.value, r.value, days, t) - (30 * s + d + mi / 60 + se / 3600))) * 3600
    table = {}
    for pid in ("ardharatrike_paksa_v1", "arya_paksa_commentary_v1", "saura_paksa_burgess_v1"):
        q = reg.get(pid).manda
        diff = []
        for body, even, odd in (("sun", q.sun_epicycle_even_deg.value, q.sun_epicycle_odd_deg.value), ("moon", q.moon_epicycle_even_deg.value, q.moon_epicycle_odd_deg.value)):
            for j, printed in enumerate(KKH_EQUATIONS[body], start=1):
                diff.append(-sid._manda_equation_deg(15.0 * j, 0.0, even, odd, q.correction_formula_type.value, q.sine_method.value) * 60 - printed)
        table[pid] = {"max_abs_arcmin": float(np.max(np.abs(diff))), "equal_after_rounding": int((np.abs(diff) <= 0.5).sum()), "n": len(diff)}
    out["khandakhadyaka_equations"] = table
    # Which epicycle do the sentences imply? The profile value is not fitted; this shows how sharply they test it.
    p = reg.get("arya_paksa_commentary_v1").model_copy(deep=True)
    scan = {}
    for size in np.arange(30.5, 32.51, 0.05):
        for f in ("moon_epicycle_even_deg", "moon_epicycle_odd_deg"):
            setattr(p.manda, f, getattr(p.manda, f).model_copy(update={"value": float(size)}))
        scan[round(float(size), 2)] = float(np.sqrt((vakya_residuals(sid, p) ** 2).mean()))
    out["best_epicycle_deg"] = min(scan, key=scan.get)
    (ROOT / "results/processed/e1_arya_external.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))
    print(np.round(vakya_residuals(sid, reg.get("arya_paksa_commentary_v1")), 2))


if __name__ == "__main__":
    main()
