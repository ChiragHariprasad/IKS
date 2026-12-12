"""Task 3.1: hypotheses for the Moon's +8.61 arcsec that classical.py leaves open. No parameter is fitted; every case is predicted from the declared constants."""
from __future__ import annotations

import math
from fractions import Fraction as F

from common import experiment, read_json, write_csv, write_json, write_text

D = "classical/imd_mean_elements/"
NAMES = ["sun", "moon", "sun_apogee", "moon_apogee", "moon_node"]
TOL = 0.75  # arcsec: the largest residual of the four other elements, which no hypothesis may make worse


def cut(x: F, places: int, how: str) -> F:
    """Daily motion kept to `places` sexagesimal digits after the arcsecond."""
    u = F(1, 60**places)
    q = x / u
    return u * (math.floor(q) if how == "truncated" else math.floor(q + F(1, 2)))


def main() -> None:
    ref, trace = read_json(D + "reference_values.json")["rows"], read_json(D + "current_computation_trace.json")
    t = F(trace["elapsed_days"])
    el = {e["element"]: (F(str(e["initial_deg"])) * 3600, abs(F(e["daily_motion_deg_per_day"])) * 3600, 1 if e["revolutions"] > 0 else -1) for e in trace["elements"]}
    # The page prints both apsides 180 degrees away; reference_values.json holds them in the model's sense.
    printed = {k: F(round(ref[k]["normalized_deg"] * 360000), 100) for k in NAMES}
    wrap = lambda x: float((x + 648000) % 1296000 - 648000)
    base = {k: wrap(i + s * r * t - printed[k]) for k, (i, r, s) in el.items()}
    rows, joint = [], []

    def add(family, case, rate=None, days=None, note="", support=""):
        res = {k: wrap(i + s * (rate or (lambda k, r: r))(k, r) * (days or t) - printed[k]) for k, (i, r, s) in el.items()}
        rows.append({"family": family, "case": case, **{f"{k}_residual_arcsec": round(v, 3) for k, v in res.items()}, "max_abs_arcsec": round(max(map(abs, res.values())), 3), "all_five_within_0.75_arcsec": all(abs(v) <= TOL for v in res.values()), "moon_removed": abs(res["moon"]) <= TOL, "source_support": support, "note": note})

    with experiment("C31-mean-moon", "3.1", "Can a daily motion kept to a few sexagesimal digits, another integer constant, or an epoch constant give the printed mean Moon?",
                    inputs=["data/profiles/saura_paksa_burgess_v1.yaml"], tolerances={"joint_arcsec": TOL}, hypotheses=["rounded daily motion", "truncated daily motion", "other revolution numbers", "other civil-day count", "Moon at the epoch"],
                    limitations=["The digits IMD keeps are not documented. A match is a possible mechanism, not an identification.", "About 2 x 8 digit cases were tried, so one chance match for the Moon alone is not unlikely."]):
        add("declared model", "exact fractions", support="profile")
        for how in ("rounded", "truncated"):
            for n in range(0, 8):
                add(f"daily motion {how}", f"{n} sexagesimal places after the arcsecond", lambda k, r, n=n, how=how: cut(r, n, how), note=f"one unit is worth {float(t / 60**n):.3g} arcsec over {float(t):.1f} days", support="IMD does not state its digits")
            for n in range(6, 13):
                add(f"daily motion {how} (decimal degrees)", f"{n} decimals of a degree", lambda k, r, n=n, how=how: F((math.floor if how == "truncated" else round)(r / 3600 * 10**n), 10**n) * 3600, support="IMD does not state its digits")
        rev = float(t * 1296000 / F(1577917828))  # effect of one revolution per mahayuga
        for d in (-1, 1):
            add("Moon revolutions", f"57753336 {d:+d}", lambda k, r, d=d: r + (F(d * 1296000, 1577917828) if k == "moon" else 0), support="no source checked has this value")
            add("civil days per mahayuga", f"1577917828 {d:+d}", lambda k, r, d=d: r * F(1577917828, 1577917828 + d), support="no source checked has this value")
        add("civil days per mahayuga", "1577917800 (Paitamaha/Ardharatrika 1577917800)", lambda k, r: r * F(1577917828, 1577917800), support="Ardharatrika school, another canon")
        a = {k: {"residual_arcsec": base[k], "digit_residue": {n: {h: round(float((cut(el[k][1], n, h) - el[k][1]) * t * el[k][2]), 3) for h in ("rounded", "truncated")} for n in (3, 4)}} for k in NAMES}
        need = base["moon"] / rev
        write_csv(D + "extended_hypotheses.csv", rows)
        best = [r for r in rows if r["moon_removed"]]
        write_json(D + "extended_summary.json", {"baseline_residuals_arcsec": base, "arcsec_per_moon_revolution": rev, "revolutions_needed": need, "cases": len(rows), "cases_removing_the_moon_residual": best, "cases_consistent_with_all_five": [r["case"] for r in rows if r["all_five_within_0.75_arcsec"]], "shift_from_digit_loss_arcsec": a})
        for r in rows:
            print(r["family"], "|", r["case"], [r[f"{k}_residual_arcsec"] for k in NAMES], r["moon_removed"], r["all_five_within_0.75_arcsec"])
        print("needed revolutions", need)


if __name__ == "__main__":
    main()
