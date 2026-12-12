"""Trace modern month assignments to their defining conjunctions and ingresses."""
from __future__ import annotations

import bisect
from collections import Counter

from common import ROOT, experiment, write_csv, write_json
from residuals import S46, S48, civil_jd, load

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.calendar.assignment import LUNAR_MONTH_NAMES, determine_lunar_month
from beyond_panchanga.events.solver import find_conjunctions, find_local_sunrise_sunset, find_solar_ingresses, find_tithi_boundaries
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time.scales import load_benchmark_locations

IMD = "imd_pac_variable_ayanamsa_de440_v1"
PAGE = "data/external_manifests/imd_1948se_raw/agrahayana.html"
STEMS = ("chait", "vais", "jyai", "ash", "shra", "bha", "asv", "kart", "marg", "paus", "magh", "phal")


def main():
    with experiment("M62-63-month-trace", "6.2,6.3", "How do published daily lunar months compare with both engines and two month rules?",
                    inputs=[S46, S48, PAGE, "data/ephemerides/de440s.bsp", f"data/profiles/{IMD}.yaml"],
                    roles={S46: "previously examined Saka 1946", S48: "development", PAGE: "archived official web page"},
                    frozen={"primary_critical_instant": "printed local sunrise", "December 7–9": "also solve engine's local sunrise",
                            "engines": ["skyfield_de440s", "astronomy_engine_vsop"], "rules": ["amanta", "purnimanta"]},
                    limitations=["Archived IMD online HTML available. The corresponding 1948 physical edition was not inspected."]):
        reg = ProfileRegistry(ROOT / "data/profiles")
        primary = reg.get(IMD)
        alternative = primary.model_copy(deep=True)
        alternative.calendar_rules.month_reckoning = alternative.calendar_rules.month_reckoning.model_copy(update={"value": "purnimanta"})
        days = {1946: load(S46)["daily"][:365], 1948: load(S48)}
        loc = load_benchmark_locations(ROOT)["IMD_Central_Station"]
        all_rows, phases, excerpt = [], [], []
        for e in ("skyfield_de440s", "astronomy_engine_vsop"):
            engine = get_engine(e, ROOT)
            for year, observations in days.items():
                lo = civil_jd(observations[0]["gregorian_date"]) - 45
                hi = civil_jd(observations[-1]["gregorian_date"]) + 45
                moons, solar = find_conjunctions(engine, primary, lo, hi), find_solar_ingresses(engine, primary, lo, hi)
                mj = [m.jd_ut for m in moons]
                for current, following in zip(moons, moons[1:]):
                    g = [x for x in solar if current.jd_ut <= x.jd_ut < following.jd_ut]
                    phases.append({"saka": year, "engine": e, "new_moon_ist": current.ist_iso, "next_new_moon_ist": following.ist_iso,
                                   "ingress_count": len(g), "ingress_ist": [x.ist_iso for x in g]})
                previous = None
                for d in observations:
                    civil = d["gregorian_date"]
                    j = civil_jd(civil) + (d["sunrise_ist_hours"] - 5.5) / 24
                    index = bisect.bisect_right(mj, j)
                    prev, next_ = moons[index - 1], moons[index]
                    tithi = 1 + int(engine.compute_state(primary, j).elongation_deg // 12)
                    step = (tithi - previous) % 30 if previous is not None else None
                    previous = tithi
                    if year == 1946:
                        expected = LUNAR_MONTH_NAMES[d["lunar_month_index"]]
                        raw = None
                    else:
                        raw = d["tithi_raw"]
                        low = raw.split(")", 1)[0].lstrip("(").lower()
                        month = next((i for i, s in enumerate(STEMS) if s in low), None)
                        expected = LUNAR_MONTH_NAMES[month] if month is not None else None
                    am, status = determine_lunar_month(engine, primary, j, moons, solar)
                    pm, _ = determine_lunar_month(engine, alternative, j, moons, solar)
                    g = [x for x in solar if prev.jd_ut <= x.jd_ut <= next_.jd_ut]
                    row = {"saka": year, "date": civil, "engine": e, "printed_jd_utc_sunrise": j, "reference_label": raw,
                           "reference_month": expected, "amanta": am, "purnimanta": pm, "month_status": status,
                           "tithi": tithi, "tithi_step": step, "previous_new_moon_ist": prev.ist_iso, "next_new_moon_ist": next_.ist_iso,
                           "ingresses_ist": [x.ist_iso for x in g], "match_amanta": am == expected}
                    all_rows.append(row)
                    if civil in ("2026-12-07", "2026-12-08", "2026-12-09"):
                        y, mon, day = map(int, civil.split("-"))
                        rise, _ = find_local_sunrise_sunset(engine, primary, y, mon, day, loc, include_sunset=False)
                        a, _ = determine_lunar_month(engine, primary, rise.jd_ut, moons, solar)
                        tithis = find_tithi_boundaries(engine, primary, j - 17, j + 16)
                        excerpt.append(row | {"solved_sunrise_ist": rise.ist_iso, "amanta_at_solved_sunrise": a,
                                              "hours_until_next_new_moon": (next_.jd_ut - rise.jd_ut) * 24,
                                              "nearby_full_moons_ist": [x.ist_iso for x in tithis if abs((x.target_deg % 360) - 180) < 0.00001]})
        text = (ROOT / PAGE).read_text(encoding="utf-8")
        raw_labels = {r["reference_label"]: text.count(r["reference_label"]) for r in excerpt}
        write_csv("modern/months/per_day_assignments.csv", all_rows)
        write_csv("modern/months/lunations.csv", phases)
        write_csv("modern/months/december_2026_trace.csv", excerpt)
        write_json("modern/months/december_2026_source_check.json", {"archived_html": PAGE, "exact_label_occurrences": raw_labels,
                   "classification": "The original archived official web page contains the December 8 Margasirsa label. Both engines resolve amanta Karttika at sunrise. Physical-edition agreement and consistent use of the month convention on this row remain unverified."})
        summary = []
        for year in days:
            for e in {r["engine"] for r in all_rows}:
                rs = [r for r in all_rows if r["saka"] == year and r["engine"] == e]
                summary.append({"saka": year, "engine": e, "days": len(rs), "amanta_mismatch": sum(not r["match_amanta"] for r in rs),
                                "status_counts": dict(Counter(r["month_status"] for r in rs)),
                                "repeated_tithis": sum(r["tithi_step"] == 0 for r in rs), "skipped_tithis": sum(r["tithi_step"] == 2 for r in rs)})
        write_json("modern/months/summary.json", summary)


if __name__ == "__main__":
    main()
