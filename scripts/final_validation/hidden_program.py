"""Fresh Swiss Ephemeris configurations with matched-coverage attribution baselines."""
from __future__ import annotations

import itertools
import time
from datetime import date, timedelta
from functools import lru_cache

import numpy as np
import pandas as pd

from common import OUT, experiment, write_csv, write_json
from run_blackbox_attribution import FACTORS, REFERENCE, SHAPE, TAU_EVENT_S, TAU_SUN_S, Library, SwissBox, consistency, forced, total_loss

from beyond_panchanga.attribution.identified_set import attribute

SEED = 202612141
HORIZONS = (1, 3, 10, 30)
N_DEV, N_TEST = 60, 300
H, B = "attribution/hidden_program/", "attribution/baselines/"
OLD = "baseline/frozen_results/results/processed/e4_blackbox_attribution.json"


class CachedLibrary(Library):
    ends = lru_cache(maxsize=32768)(Library.ends)
    sunrise = lru_cache(maxsize=32768)(Library.sunrise)
    month = lru_cache(maxsize=32768)(Library.month)


def cases(rng):
    from common import read_json
    used = {tuple(c["config"][f] for f in FACTORS) for c in read_json(OLD)["cases"]}
    configs = [c for c in itertools.product(*FACTORS.values()) if c[2] == "event" and c not in used]
    order = rng.choice(len(configs), N_DEV + N_TEST, replace=False)
    for i, idx in enumerate(order):
        cfg = dict(zip(FACTORS, configs[idx]))
        start = date(2000, 1, 5) + timedelta(days=int(rng.integers(0, 10600)))
        days = [start + timedelta(days=int(x)) for x in rng.choice(365, 30, replace=False)]
        yield i, "development" if i < N_DEV else "evaluation", cfg, days


def run(lib, definitions):
    records, factors, excluded, observations = [], [], [], []
    for i, role, cfg, days in definitions:
        t0 = time.perf_counter()
        truth = tuple(FACTORS[f].index(cfg[f]) for f in FACTORS)
        box = SwissBox(cfg)
        values = [box.day(d) for d in days]
        ok = np.ones(SHAPE, dtype=bool)
        loss = np.zeros(SHAPE)
        done = 0
        for n in HORIZONS:
            for j, o in enumerate(values[done:n], done):
                mask = consistency(lib, o)
                observations.append({"case": i, "role": role, "ordinal": j + 1, "day": days[j].isoformat(), **o,
                                     "eligible_candidates": int(mask.sum()), "intersection_size": int((ok & mask).sum())})
                if ok[truth] and not mask[truth]:
                    excluded.append({"case": i, "role": role, "day": days[j].isoformat(), "ordinal": j + 1,
                                     "true_candidate": cfg, "printed_observation": o, "prior_candidates": int(ok.sum())})
                ok &= mask
            loss += total_loss(lib, values[done:n])
            done = n
            got = attribute(ok, FACTORS, REFERENCE)
            choices = forced(loss)
            best = choices["best fit, forced"]
            n_wrong = sum(cfg[f] != v for f, v in got.identified.items())
            records.append({"case": i, "role": role, "days": n, "configuration": cfg, "status": got.status,
                            "retained_truth": bool(ok[truth]), "set_size": got.n_consistent,
                            "reported": len(got.identified), "wrong": n_wrong, "fully_correct": got.status == "identified" and n_wrong == 0,
                            "elapsed_s": time.perf_counter() - t0, "selected": got.identified,
                            **{m + " exact": choice == truth for m, choice in choices.items()}})
            for j, (f, options) in enumerate(FACTORS.items()):
                alternatives = np.take(loss, [z for z in range(len(options)) if z != best[j]], axis=j)
                factors.append({"case": i, "role": role, "days": n, "factor": f, "truth": cfg[f], "set_report": got.identified.get(f),
                                "set_reported": f in got.identified, "set_wrong": f in got.identified and got.identified[f] != cfg[f],
                                "best_fit": options[best[j]], "best_wrong": best[j] != truth[j],
                                "best_separation_per_day": (float(alternatives.min()) - float(loss[best])) / n})
        if (i + 1) % 30 == 0:
            print(f"{i + 1} configurations", flush=True)
    return records, factors, excluded, observations


def metrics(records, rows):
    summary, curve, matched, calibrated = [], [], [], []
    rng = np.random.default_rng(SEED + 1)
    for n in HORIZONS:
        eval_f = rows[(rows.role == "evaluation") & (rows.days == n)]
        dev_f = rows[(rows.role == "development") & (rows.days == n)]
        ev = records[(records.role == "evaluation") & (records.days == n)]
        choices = sorted({0, *np.quantile(dev_f.best_separation_per_day, np.linspace(0, 1, 21))})
        for threshold in choices:
            for cohort, data in (("development", dev_f), ("evaluation", eval_f)):
                selected = data[data.best_separation_per_day >= threshold]
                curve.append({"days": n, "cohort": cohort, "threshold": threshold, "coverage": len(selected) / len(data),
                              "errors": int(selected.best_wrong.sum()), "reported": len(selected),
                              "conditional_error": float(selected.best_wrong.mean()) if len(selected) else None})
        safe = [r for r in curve if r["days"] == n and r["cohort"] == "development" and r["errors"] == 0 and r["reported"] > 0]
        threshold = min(safe, key=lambda r: r["threshold"])["threshold"] if safe else None
        calibrated.append({"days": n, "threshold": threshold, "rule": "largest development coverage among candidate thresholds with zero development errors"})
        selectors = (("set", eval_f.set_reported, "set_wrong"), ("best matched", eval_f.set_reported, "best_wrong"),
                     ("best abstention", eval_f.best_separation_per_day >= threshold if threshold is not None else np.zeros(len(eval_f), bool), "best_wrong"))
        for name, selected, col in selectors:
            f = eval_f[selected]
            matched.append({"days": n, "method": name, "reported": len(f), "errors": int(f[col].sum()),
                            "configurations_with_errors": f.loc[f[col], "case"].nunique(),
                            "factor_coverage": len(f) / len(eval_f), "conditional_error": float(f[col].mean()) if len(f) else None})
        groups = ev[["reported", "wrong"]].to_numpy()
        totals = groups[rng.integers(0, len(ev), (4000, len(ev)))].sum(axis=1)
        summary.append({"days": n, "configurations": len(ev), "factor_coverage": ev.reported.sum() / len(eval_f),
                        "factor_coverage_ci95": np.quantile(totals[:, 0] / len(eval_f), [.025, .975]), "wrong_factors": int(ev.wrong.sum()),
                        "configurations_with_errors": int((ev.wrong > 0).sum()), "truth_excluded": int((~ev.retained_truth).sum()),
                        "empty": int((ev.set_size == 0).sum()), "fully_correct": int(ev.fully_correct.sum()),
                        "joint_status": int((ev.status == "jointly_identified").sum()), "median_set_size": ev.set_size.median(),
                        "set_size_counts": ev.set_size.value_counts().to_dict()})
    write_csv(H + "table_xiv_compatible_fresh.csv", summary)
    write_csv(B + "risk_coverage_curves.csv", curve)
    write_csv(B + "calibration_results.csv", [r for r in curve if r["cohort"] == "development"])
    write_csv(B + "matched_coverage_results.csv", matched)
    write_json(B + "frozen_thresholds.json", calibrated)


def main():
    with experiment("A83-84-hidden-fresh", "8.3,8.4,8.8", "How accurately do identified sets and comparator decisions recover fresh configurations?",
                    inputs=["scripts/run_blackbox_attribution.py", "data/ephemerides/de440s.bsp", f"reports/final_validation/{OLD}"], seed=SEED,
                    frozen={"configuration_sampling": "without replacement within the event solar-evaluation subset",
                            "development": N_DEV, "evaluation": N_TEST, "prefix_days": HORIZONS,
                            "calibration": "quantiles of normalized best-to-competing-factor loss gap evaluated on development only",
                            "calibrated_rule": "largest development coverage with zero wrong factors, or abstain"},
                    tolerances={"event_s": TAU_EVENT_S, "sunrise_s": TAU_SUN_S},
                    limitations=["Fresh independently seeded configurations within a previously used Swiss Ephemeris program family.",
                                 "Development and evaluation use disjoint configurations and exclude every historical evaluation configuration."]) as m:
        definitions = list(cases(np.random.default_rng(SEED)))
        write_csv(H + "fresh_schedule.csv", [{"case": i, "role": r, "configuration": c, "dates": [d.isoformat() for d in days]} for i, r, c, days in definitions])
        lib = CachedLibrary()
        i, _, cfg, days = definitions[0]
        control = SwissBox(cfg).day(days[0])
        assert np.array_equal(consistency(lib, control), consistency_uncached(lib, control))
        records, factors, excluded, raw = run(lib, definitions)
        m["cache"] = {k: getattr(lib, k).cache_info()._asdict() for k in ("ends", "sunrise", "month")}
        write_csv(H + "per_configuration_results.csv", records)
        write_csv(H + "per_factor_results.csv", factors)
        write_csv(H + "true_candidate_exclusions.csv", excluded)
        write_csv(B + "per_configuration_results.csv", records)
        path = OUT / H / "raw_observations.parquet"
        pd.DataFrame(raw).to_parquet(path, index=False)
        metrics(pd.DataFrame(records), pd.DataFrame(factors))


def consistency_uncached(lib, control):
    class Uncached:
        ends = lambda self, *args: Library.ends(lib, *args)
        sunrise = lambda self, *args: Library.sunrise(lib, *args)
        month = lambda self, *args: Library.month(lib, *args)
        angle = lib.angle
    return consistency(Uncached(), control)


if __name__ == "__main__":
    main()
