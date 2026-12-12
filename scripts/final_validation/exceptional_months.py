"""Resolve the two long-range kshaya intervals at exact event roots."""
from common import ROOT, experiment, read_json, write_csv
from months import IMD

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.calendar.assignment import determine_lunar_month
from beyond_panchanga.events.solver import find_conjunctions, find_solar_ingresses, find_tithi_boundaries
from beyond_panchanga.profiles import ProfileRegistry

ABS = "reproducibility/replays/classical/attempt-01/e1_classical_validation.json"


def main():
    summary = read_json(ABS)["intercalation_1900_2050"]
    targets = summary["kshaya_new_moon_jd"]
    with experiment("M62-kshaya-1963-1983", "6.2", "What are the measured event boundaries of the two suppressed-month intervals?",
                    inputs=[f"reports/final_validation/{ABS}", "data/ephemerides/de440s.bsp", f"data/profiles/{IMD}.yaml"],
                    frozen={"target_rounded_new_moon_jds": targets, "window_days": [-2, 36], "ingress_rule": "at least two between successive conjunctions"},
                    limitations=["Cross-engine confirmation under one shared month rule."]):
        p = ProfileRegistry(ROOT / "data/profiles").get(IMD)
        rows = []
        for key in ("skyfield_de440s", "astronomy_engine_vsop"):
            eng = get_engine(key, ROOT)
            for target in targets:
                a, b = find_conjunctions(eng, p, target - 2, target + 36)
                solar = find_solar_ingresses(eng, p, a.jd_ut, b.jd_ut)
                full = [x for x in find_tithi_boundaries(eng, p, a.jd_ut, b.jd_ut) if abs(x.target_deg % 360 - 180) < 1e-7]
                name, status = determine_lunar_month(eng, p, (a.jd_ut + b.jd_ut) / 2, [a, b], solar)
                assert round(a.jd_ut) == target and len(solar) == 2 and len(full) == 1
                rows.append({"engine": key, "first_new_moon": a.ist_iso, "first_new_moon_jd": a.jd_ut,
                             "full_moon": full[0].ist_iso, "next_new_moon": b.ist_iso, "next_new_moon_jd": b.jd_ut,
                             "solar_ingress_1": solar[0].ist_iso, "solar_ingress_2": solar[1].ist_iso, "amanta_name": name, "status": status})
        write_csv("modern/months/kshaya_intervals.csv", rows)


if __name__ == "__main__":
    main()
