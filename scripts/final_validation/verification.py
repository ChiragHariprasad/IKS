"""Phase 1, tasks 1.1 to 1.4: negative epoch, property layer, defect corpus, layer experiment."""
from __future__ import annotations

import itertools
import json
import math
import subprocess
import sys
from math import comb

import numpy as np
from common import OUT, ROOT, experiment, read_json, write_csv, write_json, write_text
from faultlib import (
    BOUND, CENTRAL, ELEMENTS, LAYERS, REAL, Almanac, Replay, ceil_index, compare, context, frozen_metamorphic, frozen_property, golden,
    structural, structural_by_rule, strengthened_by_day, strengthened_property,
)
from run_fault_study import structural as historical_structural

from beyond_panchanga.coordinates.sidereal import ayanamsa_deg
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time.scales import gregorian_to_jd
from beyond_panchanga.verification.contracts import DAY_PIPELINE, check_day, check_transition

GOLD = "data/golden_vectors/imd_1946_heldout.json"
EXT = ROOT / "tmp/external"
KALI = 588465.5
SEED, SUITE = 20261212, 12
HELD = gregorian_to_jd(2024, 3, 21) + np.arange(365)
PURN = {"purnimanta": True}


def cfg_of(fid):
    return PURN if fid == "purnimanta_by_full_moon" else None


def upstream(repo: str, *args: str) -> str:
    return subprocess.run(["git", "-C", str(EXT / repo.replace("/", "_")), *args], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout


def negative_epoch(de, aya):
    d = "verification/negative_epoch/"
    with experiment("V11-negative-epoch", "1.1", "Is the structural detection of b826fb26 a Saka 1946 detection?", inputs=[GOLD], roles={GOLD: "civil dates only"},
                    frozen={"rules": "structural layer of scripts/run_fault_study.py, unchanged"}, hypotheses=["probe outside the evaluated dates", "baseline violation", "effect on positive day counts"]):
        write_text(d + "original_commit_diff.txt", upstream("bdsatish/drik-panchanga", "show", "b826fb26") or "upstream clone unavailable")
        trunc, floor = Almanac(de, aya, HELD, None, "truncated_kali_day"), Almanac(de, aya, HELD)
        rows = [{"jd0": j, "elapsed_days": j - KALI, "correct_floor": int(floor.kali_day(j)), "faulty_truncation": int(trunc.kali_day(j)), "differs": bool(floor.kali_day(j) != trunc.kali_day(j))} for j in HELD]
        # the second upstream expression, elapsed Kali year, on the same dates
        year = 365.25636
        for r in rows:
            x = [(r["elapsed_days"] + (4 - m) * 30) / year for m in range(1, 13)]
            r["elapsed_year_differs_for_any_month"] = any(math.floor(v) != int(v) for v in x)
        write_csv(d + "replay_comparison.csv", rows)
        cases = []
        for label, x in [("far before", -1234567.0), ("integer before", -1.0), ("just below -1", np.nextafter(-1.0, -2)), ("just above -1", np.nextafter(-1.0, 0)), ("negative fraction", -0.5), ("negative fraction -2.3", -2.3),
                         ("just before epoch", -1e-9), ("epoch", 0.0), ("just after epoch", 1e-9), ("positive fraction", 0.5), ("just below 1", np.nextafter(1.0, 0)), ("integer after", 1.0),
                         ("just above 1", np.nextafter(1.0, 2)), ("positive fraction 2.7", 2.7), ("Saka 1946 first day", HELD[0] - KALI), ("Saka 1946 sunrise", HELD[0] - KALI + 0.0208)]:
            f, t, h = math.floor(x), math.trunc(x), math.floor(x)
            through_jd = {"floor": int(floor.kali_day(KALI + x)), "trunc": int(trunc.kali_day(KALI + x))}
            cases.append({"case": label, "elapsed_days": repr(float(x)), "truncation_toward_zero": t, "floor_division": f, "expired_day_rule": h, "fault_visible": t != f,
                          "pipeline_floor_via_jd": through_jd["floor"], "pipeline_truncation_via_jd": through_jd["trunc"], "jd_resolution_days": float(np.spacing(KALI))})
        write_csv(d + "boundary_tests.csv", cases)
        trace = {}
        for name, a in (("baseline", floor), ("mutant", trunc)):
            by = structural_by_rule(a)
            trace[name] = {"historical_layer_flagged_days": int(historical_structural(a).sum()), "flagged_days_by_rule_on_evaluated_dates": {k: int(v.sum()) for k, v in by.items()}}
        probe = KALI + np.arange(-3, 4) + 0.3
        trace["responsible_rule"] = {"code": "scripts/run_fault_study.py structural(): probe = 588465.5 + arange(-3, 4) + 0.3; bad |= True", "output_field": "kali_day", "probe_jd": probe.tolist(),
                                     "probe_floor": floor.kali_day(probe).tolist(), "probe_truncation": trunc.kali_day(probe).tolist(), "effect": "one failed probe near 3102 BCE marks all 365 days of Saka 1946"}
        write_json(d + "structural_detection_trace.json", trace)
        n_diff = sum(r["differs"] for r in rows)
        write_json(d + "trigger_conditions.json", {
            "faulty": "int(x)", "corrected": "floor(x)", "differ_iff": "x < 0 and x is not an integer", "affected_outputs": {"kali_day": "x = jd - 588465.5", "kali, saka, vikrama year": "x = (jd - 588465.5 + (4 - month) * 30) / sidereal_year"},
            "kali_day_trigger": "JD < 588465.5 (before 18 February 3102 BCE, Julian) with a day fraction", "year_trigger": "first negative for JD below 588465.5 + 240 days (month 12)",
            "saka_1946_dates_triggering": n_diff, "saka_1946_dates": len(rows)})
        write_text(d + "findings.md", f"""# Negative-epoch defect (bdsatish b826fb26)

**Classification of the original 1.00: incorrectly measured, and incorrectly documented as a Saka 1946 detection.** The rule itself is right.

- `int(x)` and `floor(x)` differ only for negative, non-integer `x`. The day count is negative only before JD 588465.5.
- On the {len(rows)} dates of Saka 1946 the two expressions give the same value on {len(rows) - n_diff} dates. The elapsed-year expression in the same commit also agrees on all of them.
- The structural layer evaluates `kali_day` at seven fixed instants around 3102 BCE, whatever dates are under test, and on failure sets the flag for every day. That produced 365 of 365 flagged days and P = 1.00.
- The unmutated baseline passes the same probe, so this is not a violation that the baseline already has.
- With the rule applied to the dates under test, the mutant is flagged on {int(structural(trunc).sum())} days. Its detection probability in Saka 1946 is 0.
- A test placed at the epoch does detect the defect: see `boundary_tests.csv`. That is a targeted test and is kept apart from the Saka 1946 probabilities.
""")


def property_layer(de, aya):
    d = "verification/property/"
    with experiment("V12-property", "1.2", "Why do range properties miss the weekday and month encoding defects?", inputs=[GOLD], frozen={"contract": DAY_PIPELINE.name}, seed=SEED,
                    hypotheses=["checks read internal longitudes, mutations change printed integers"], limitations=["The strengthened suite was written with full knowledge of the 13 defects; its scores are development results."]):
        base = {str(c): Replay(de, aya, HELD, c) for c in (None, PURN)}
        base_s = {k: strengthened_property(a) for k, a in base.items()}
        base_o = {k: frozen_property(a) for k, a in base.items()}
        orig, strong, traces = [], [], {}
        for fid in [None, *REAL]:
            c = cfg_of(fid)
            a = Replay(de, aya, HELD, c, fid)
            o, s = frozen_property(a), strengthened_property(a)
            rules = {}
            for day, names in enumerate(strengthened_by_day(a)):
                for r in names:
                    rules.setdefault(r, []).append(day)
            if fid:
                o, s = o & ~base_o[str(c)], s & ~base_s[str(c)]
            name = fid or "unmodified"
            orig.append({"program": name, "suite": "original", "flagged_days": int(o.sum()), "days": 365, "detected": bool(o.any() and fid)})
            strong.append({"program": name, "suite": "strengthened", "flagged_days": int(s.sum()), "days": 365, "detected": bool(s.any() and fid), "rules": {k: len(v) for k, v in rules.items()}})
            traces[name] = {r: {"days": len(v), "first_date_index": v[0]} for r, v in rules.items()}
        write_csv(d + "original_results.csv", orig)
        write_csv(d + "strengthened_results.csv", strong)
        write_json(d + "output_contracts.json", {
            "contract": {"name": DAY_PIPELINE.name, "index_ranges": DAY_PIPELINE.index_ranges, "daily_steps": DAY_PIPELINE.daily_steps, "counters": DAY_PIPELINE.counters, "flags": DAY_PIPELINE.flags},
            "evidence": {"vara": "0 = Monday; data/golden_vectors/imd_1946_heldout.json gives 3 for Thursday 2024-03-21", "tithi..karana": "1-based, Almanac._build and calendar/assignment.py", "month": "1 = Caitra"},
            "public_record": "names plus 1-based indices, calendar/assignment.py DailyPanchangaRecord; checked by check_daily_record",
            "pipeline_stages": {
                "1 astronomical computation": "Almanac.longitudes; frozen_property reads elongation, lunar longitude and solar rate here",
                "2 calendrical assignment": "Almanac._build index/month arrays; tests/property/test_invariants.py reads InstantElements here, for the production engine only",
                "3 internal enumeration": "vara_offset and month_modulo change the integers here, after every quantity that frozen_property reads",
                "4 domain object": "DailyPanchangaRecord uses names from date.weekday(), so the production code cannot express either defect",
                "5-6 serialisation and print": "no separate stage in the day-level replay: the arrays are the output", "7 verification": "frozen_property returns without reading vara, month or any index"}})
        write_json(d + "detection_traces.json", traces)
        # valid variants, boundary values, malformed output
        fp = []
        rng = np.random.default_rng(SEED)
        offsets = [0.0, 22.4107910 - 23.8570923, 23.7602400 - 23.8570923, -24.2]
        stations = [CENTRAL, (28.65, 77.2167), (13.0667, 80.25), (22.5833, 88.3833), (18.9667, 72.8333)]
        for k in range(100):
            c = {"alt": float(rng.choice([-47, -50, -34, -16, 0])), "purnimanta": bool(rng.integers(2)), "extra_aya": float(rng.choice(offsets)), "station": stations[int(rng.integers(5))]}
            a = Replay(de, aya, HELD, c)
            fp.append({"kind": "valid convention", "case": json.dumps(c), "original_flagged_days": int(frozen_property(a).sum()), "strengthened_flagged_days": int(strengthened_property(a).sum()), "rules": sorted({r for x in strengthened_by_day(a) for r in x}), "expected": "pass"})
        good = {"vara": 0, "tithi": 1, "nakshatra": 1, "yoga": 1, "karana": 1, "month": 1, "adhika": False, "kali_day": 0, "civil_start": 9.77, "angles": {"elongation": 0.0}, "sunrise": 10.0, "sunset": 10.5, "next_sunrise": 11.0,
                "ends": {k: [10.2, 10.8] for k in ELEMENTS}}
        for name, (lo, hi) in DAY_PIPELINE.index_ranges.items():
            for v in (lo, hi):
                fp.append({"kind": "boundary value", "case": f"{name}={v}", "strengthened_flagged_days": int(bool(check_day(good | {name: v}))), "expected": "pass"})
            for v in (lo - 1, hi + 1, None, float("nan"), str(lo)):
                r = check_day(good | {name: v})
                fp.append({"kind": "malformed", "case": f"{name}={v!r}", "strengthened_flagged_days": int(bool(r)), "rules": r, "expected": "flag"})
        bad_cases = {"sunrise NaN": {"sunrise": float("nan")}, "sunset before sunrise": {"sunset": 9.9}, "endings reversed": {"ends": {k: [10.8, 10.2] for k in ELEMENTS}}, "ending after next sunrise": {"ends": {k: [11.4] for k in ELEMENTS}},
                     "endings missing": {"ends": {}}, "angle 360": {"angles": {"elongation": 360.0}}, "adhika as text": {"adhika": "no"}}
        for k, c in bad_cases.items():
            r = check_day(good | c)
            fp.append({"kind": "malformed", "case": k, "strengthened_flagged_days": int(bool(r)), "rules": r, "expected": "flag"})
        fp.append({"kind": "malformed", "case": "tithi 5 -> 4", "strengthened_flagged_days": int(bool(check_transition(good | {"tithi": 5}, good | {"tithi": 4, "vara": 1, "karana": 2, "kali_day": 1}))), "rules": check_transition(good | {"tithi": 5}, good | {"tithi": 4, "vara": 1, "karana": 2, "kali_day": 1}), "expected": "flag"})
        write_csv(d + "false_positive_results.csv", fp)
        ok = lambda r: (r["strengthened_flagged_days"] > 0) == (r["expected"] == "flag")
        write_json(d + "before_after_comparison.json", {
            "original": {"defects_detected": [r["program"] for r in orig if r["detected"]], "n": 13}, "strengthened": {"defects_detected": [r["program"] for r in strong if r["detected"]], "n": 13},
            "status_of_strengthened_suite": "development: written after the defects were known", "checks_behaving_as_expected": sum(map(ok, fp)), "checks": len(fp), "unexpected": [r for r in fp if not ok(r)],
            "cause": "frozen_property never reads an index. It tests elongation, lunar longitude and solar rate, which both defects leave unchanged."})


def detection(k: int, n: int, size: int = SUITE) -> float:
    return 1 - comb(n - k, size) / comb(n, size)


def layers(de, ae, aya):
    d = "verification/layers/"
    days = json.loads((ROOT / GOLD).read_text(encoding="utf-8"))["daily"][:365]
    old = read_json("baseline/frozen_results/results/processed/e3_real_defects.json")
    with experiment("V14-layers", "1.4", "What does each layer detect once the replay is corrected?", inputs=[GOLD], roles={GOLD: "golden layer; already examined, so this is a re-measurement"}, seed=SEED, tolerances=BOUND,
                    frozen={"suite_days": SUITE, "monte_carlo_suites": 20000}, statistics="hypergeometric probability, checked by Monte Carlo", limitations=["golden layer has no reference for purnimanta output: 0 testable dates"]):
        names = LAYERS + ["property_strengthened"]
        flag, clean, rows = {}, {}, []
        for c in (None, PURN):
            for fid in [None, *[f for f in REAL if cfg_of(f) == c]]:
                make = lambda extra, fid=fid, c=c: Replay(de, aya, HELD, (c or {}) | extra, fid)
                a = make({})
                truth = Replay(de, aya, HELD, c)
                f = {"golden": golden(a, days, BOUND) if c is None else np.zeros(365, bool), "property": frozen_property(a), "metamorphic": frozen_metamorphic(a, make),
                     "differential": compare(a, Replay(ae, aya, HELD, c), BOUND), "structural": structural(a), "property_strengthened": strengthened_property(a)}
                # A date triggers the defect when any printed output changes at all (1 ms for times).
                trig = compare(a, truth, {"event": 1e-3, "sunrise": 1e-3}) | (a.kali_day(HELD) != truth.kali_day(HELD))
                if fid is None:
                    clean[str(c)] = f
                    continue
                f = {k: v & ~clean[str(c)][k] for k, v in f.items()}
                flag[fid] = f | {"trigger": trig}
                for i in range(365):
                    if trig[i] or any(v[i] for v in f.values()):
                        rows.append({"defect": fid, "date": days[i]["gregorian_date"], "triggered": bool(trig[i]), **{k: bool(v[i]) for k, v in f.items()}})
        write_csv(d + "per_defect_per_day.csv", rows or [{"defect": "none"}])
        np.savez_compressed(OUT / d / "flags.npz", **{f"{fid}__{k}": v for fid, f in flag.items() for k, v in f.items()})
        matrix, mc = [], []
        rng = np.random.default_rng(SEED)
        suites = np.array([rng.choice(365, SUITE, replace=False) for _ in range(20000)])
        for fid, f in flag.items():
            for k in names:
                testable = 0 if (k == "golden" and cfg_of(fid)) else 365
                n = int(f[k].sum())
                others = np.any([f[j] for j in LAYERS if j != k.replace("_strengthened", "")], axis=0)
                p = detection(n, testable) if testable else None
                e = float(f[k][suites].any(axis=1).mean()) if testable else None
                reason = "detected" if n else "no reference output for this convention" if not testable else "defect not triggered on these dates" if not f["trigger"].any() else "change is below the layer's tolerance or outside what it reads"
                matrix.append({"defect": fid, "layer": k, "testable_dates": testable, "triggering_dates": int(f["trigger"].sum()), "detecting_dates": n, "false_detections_unmutated": int(clean[str(cfg_of(fid))][k].sum()),
                               "p_detect_12_days": p, "p_monte_carlo": e, "unique_dates": int((f[k] & ~others).sum()), "overlapping_dates": int((f[k] & others).sum()), "reason": reason})
                if testable:
                    se = math.sqrt(max(p * (1 - p), 1e-12) / len(suites))
                    mc.append({"defect": fid, "layer": k, "N": testable, "k": n, "analytical": p, "empirical": e, "suites": len(suites), "standard_error": se, "z": (e - p) / se if 0 < p < 1 else 0.0})
        write_csv(d + "layer_detection_matrix.csv", matrix)
        write_csv(d + "analytical_vs_empirical.csv", mc)

        def score(sub):
            p = {fid: detection(int(np.any([f[k] for k in sub], axis=0).sum()), 365) for fid, f in flag.items()}
            return {"expected_detected": sum(p.values()), "reliably_detected_p95": sum(v >= 0.95 for v in p.values()), "never_detected": sum(v == 0 for v in p.values()), "n_defects": len(p)}
        full, strong = LAYERS, [("property_strengthened" if k == "property" else k) for k in LAYERS]
        write_csv(d + "pairwise_ablation.csv", [{"layers": "+".join(s), **score(s)} for s in [*[(k,) for k in names], *itertools.combinations(LAYERS, 2), *itertools.combinations(strong, 2)]])
        write_csv(d + "leave_one_out.csv", [{"suite": n, "removed": k or "none", **score([x for x in s if x != k])} for n, s in (("original", full), ("strengthened", strong)) for k in [None, *s]])
        table = []
        for fid in REAL:
            o = old["real_defects"][fid]
            for k in LAYERS:
                new = next(m for m in matrix if m["defect"] == fid and m["layer"] == k)
                table.append({"defect": fid, "commit": REAL[fid][1], "layer": k, "original_flagged_days": o["flagged_days"][k], "original_p": o["detection_probability"][k], "corrected_flagged_days": new["detecting_dates"], "corrected_p": new["p_detect_12_days"],
                              "changed": o["flagged_days"][k] != new["detecting_dates"], "testable_dates": new["testable_dates"]})
            new = next(m for m in matrix if m["defect"] == fid and m["layer"] == "property_strengthened")
            table.append({"defect": fid, "commit": REAL[fid][1], "layer": "property_strengthened", "corrected_flagged_days": new["detecting_dates"], "corrected_p": new["p_detect_12_days"], "testable_dates": 365})
        write_csv(d + "table_xi_original_vs_corrected.csv", table)
        sub = old["layer_subsets"]["+".join(LAYERS)]
        write_json(d + "summary.json", {"original_full": sub, "corrected_full_original_layers": score(full), "corrected_full_strengthened": score(strong), "max_abs_z_analytical_vs_monte_carlo": max(abs(r["z"]) for r in mc),
                                        "clean_year_flagged_days": {k: {n: int(v.sum()) for n, v in f.items()} for k, f in clean.items()}})


def main(which: str | None = None) -> None:
    de, ae, aya = context()
    if which in (None, "1.1"):
        negative_epoch(de, aya)
    if which in (None, "1.2"):
        property_layer(de, aya)
    if which in (None, "1.4"):
        layers(de, ae, aya)


if __name__ == "__main__":
    main(*sys.argv[1:])
