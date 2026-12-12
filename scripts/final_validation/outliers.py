"""Strict attribution and a separate bounded day-outlier experiment."""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from common import OUT, experiment, write_csv, write_json
from hidden_program import CachedLibrary, HORIZONS
from run_blackbox_attribution import FACTORS, REFERENCE, SHAPE, TAU_EVENT_S, TAU_SUN_S, consistency

from beyond_panchanga.attribution.identified_set import attribute
from beyond_panchanga.time.scales import gregorian_to_jd

D, SEED = "attribution/outliers/", 202612144
RAW = "attribution/hidden_program/raw_observations.parquet"
CASES = "attribution/hidden_program/per_configuration_results.csv"
MONTH_EVIDENCE = "modern/months/per_day_assignments.csv"
EVENT_EVIDENCE = "modern/residuals/all_events.parquet"
TITHI_NAMES = ("Pratipad", "Dvitiya", "Tritiya", "Chaturthi", "Panchami", "Shashthi", "Saptami", "Ashtami",
               "Navami", "Dasami", "Ekadasi", "Dvadasi", "Trayodasi", "Chaturdasi")


def main():
    with experiment("A87-outliers", "8.7", "How does strict attribution respond to timestamp and label errors in a fixed cohort?",
                    inputs=[f"reports/final_validation/{RAW}", f"reports/final_validation/{CASES}", "data/ephemerides/de440s.bsp"], seed=SEED,
                    frozen={"configuration_subsample": 36, "prefixes": HORIZONS, "timestamp_offsets_s": [30, 60, 120, 300],
                            "corruption_positions": [1, 3, 5], "robust_day_counts": [0, 1, 2, 3]},
                    tolerances={"event_s": TAU_EVENT_S, "sunrise_s": TAU_SUN_S},
                    limitations=["Optional robustness counts whole failed days. Observation-level robustness and real application corruption are outside this run."]):
        obs, cfg = pd.read_parquet(OUT / RAW), pd.read_csv(OUT / CASES)
        lib, rng = CachedLibrary(), np.random.default_rng(SEED)
        ids = rng.choice(obs[obs.role == "evaluation"]["case"].unique(), 36, replace=False)
        strict, robust, cap = [], [], []
        for key in ids:
            group = obs[obs["case"] == key].sort_values("ordinal")
            config = json.loads(cfg[cfg["case"] == key]["configuration"].iloc[0])
            true = tuple(FACTORS[f].index(config[f]) for f in FACTORS)
            clean = group[["jd0", "sunrise", "tithi", "nakshatra", "yoga", "tithi_index", "month"]].to_dict("records")
            masks = [consistency(lib, o) for o in clean]
            sign = int(rng.choice([-1, 1]))
            cases = [("clean", {}, (), ()), ("missing_day", {}, (0,), ()), ("duplicate_day", {}, (), (0,)),
                     ("bad_label", {0: {"tithi_index": (clean[0]["tithi_index"] + 5) % 30}}, (), ())]
            for s in (30, 60, 120, 300):
                field_updates = {j: {"yoga": clean[j]["yoga"] + sign * s / 86400} for j in (0, 2, 4)}
                cases += [(f"single_{s}s", {0: field_updates[0]}, (), ()), (f"multiple_{s}s", field_updates, (), ())]
            cases.append(("mixed", {0: {"month": (clean[0]["month"] + 2) % 12, "tithi": clean[0]["tithi"] + sign * 120 / 86400},
                                     2: {"yoga": clean[2]["yoga"] + sign * 300 / 86400}}, (), ()))
            for name, changes, removed, duplicated in cases:
                changed_masks = {j: consistency(lib, clean[j] | update) for j, update in changes.items()}
                for n in HORIZONS:
                    indices = [j for j in range(n) if j not in removed] + [j for j in duplicated if j < n]
                    invalid_days = np.zeros(SHAPE, np.int16)
                    for j in sorted(set(indices)):
                        invalid_days += ~changed_masks.get(j, masks[j])
                    for m in range(4):
                        allowed = invalid_days <= m
                        got = attribute(allowed, FACTORS, REFERENCE)
                        wrong = sum(config[f] != v for f, v in got.identified.items())
                        row = {"case": int(key), "prefix_days": n, "observed_records": len(indices),
                               "corruption": name, "days_corrupted": sum(j < n for j in changes), "allowed_bad_days": m,
                               "true_candidate_bad_days": int(invalid_days[true]), "retained": bool(allowed[true]),
                               "set_size": got.n_consistent, "status": got.status,
                               "reported_factors": len(got.identified), "wrong_factors": wrong,
                               "full_correct": got.status == "identified" and wrong == 0}
                        robust.append(row)
                        if m == 0:
                            strict.append(row)
        write_csv(D + "strict_results.csv", strict)
        write_csv(D + "robust_day_results.csv", robust)
        aggregate = (pd.DataFrame(robust).groupby(["prefix_days", "corruption", "allowed_bad_days"])
                     .agg(n=("case", "size"), retained=("retained", "sum"), mean_set_size=("set_size", "mean"),
                          reported=("reported_factors", "sum"), wrong=("wrong_factors", "sum"),
                          complete=("full_correct", "sum")).reset_index())
        write_csv(D + "retention_vs_corruption.csv", aggregate.to_dict("records"))
        write_json(D + "summary.json", {"configuration_sample": len(ids), "strict": [r for r in aggregate.to_dict("records") if r["allowed_bad_days"] == 0],
                   "duplicates": "In strict attribution a repeated record leaves the existing intersection unchanged.",
                   "guarantee": "A configuration is retained by the bounded-day method when it violates constraints on at most the allowed number of observed days."})

def december():
    with experiment("A87-december-label", "8.7", "Does the original December 8 month label change attribution in a fixed daily observation window?",
                    inputs=[f"reports/final_validation/{MONTH_EVIDENCE}", f"reports/final_validation/{EVENT_EVIDENCE}",
                            "data/ephemerides/de440s.bsp"], frozen={"civil_dates": ["2026-11-25", "2026-12-24"],
                            "counterfactuals": ["published labels", "omit December 8 month only", "replace December 8 month with model amanta"]},
                    tolerances={"event_s": TAU_EVENT_S, "sunrise_s": TAU_SUN_S},
                    limitations=["Replacement label is a diagnostic counterfactual. The actual source output is preserved."]):
        from beyond_panchanga.calendar.assignment import LUNAR_MONTH_NAMES
        lib = CachedLibrary()
        months = pd.read_csv(OUT / MONTH_EVIDENCE)
        months = months[(months.engine == "skyfield_de440s") & months.date.between("2026-11-25", "2026-12-24")]
        events = pd.read_parquet(OUT / EVENT_EVIDENCE)
        events = events[(events.saka == 1948) & events.date.between("2026-11-25", "2026-12-24") & events.status.eq("matched")]
        rows = []
        for scenario in ("published", "omit", "counterfactual"):
            state = np.ones(SHAPE, bool)
            for m in months.itertuples():
                rows_today = events[events.date == m.date].sort_values("ordinal")
                half, label_text = m.reference_label.split(")", 1)
                term = label_text.split()[0]
                tid = {"Purnima": 14, "Amavasya": 29}.get(term)
                if tid is None:
                    tid = TITHI_NAMES.index(term) + (15 if "Krishna" in half else 0)
                o = {"jd0": gregorian_to_jd(*map(int, m.date.split("-"))), "sunrise": m.printed_jd_utc_sunrise, "tithi_index": tid}
                if scenario != "omit" or m.date != "2026-12-08":
                    label = m.amanta if m.date == "2026-12-08" and scenario == "counterfactual" else m.reference_month
                    o["month"] = LUNAR_MONTH_NAMES.index(label)
                for k in ("tithi", "nakshatra", "yoga"):
                    subset = rows_today[rows_today.element == k]
                    if len(subset):
                        o[k] = subset["printed_jd_utc"].iloc[0]
                mask = consistency(lib, o)
                state &= mask
                a = attribute(state, FACTORS, REFERENCE)
                rows.append({"scenario": scenario, "civil_date": m.date, "survivors": a.n_consistent,
                             "daily_survivors": int(mask.sum()), "reported": a.identified})
        write_csv(D + "december_2026_label_counterfactual.csv", rows)


if __name__ == "__main__":
    if sys.argv[1:] != ["december"]:
        main()
    december()
