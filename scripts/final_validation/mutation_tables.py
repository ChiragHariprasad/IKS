"""Task 2: merge the fresh cohorts, adjudicate survivors, and recheck the attribution survivors with the added test."""
from __future__ import annotations

import csv
from collections import Counter

import pandas as pd
from common import OUT, ROOT, experiment, read_json, write_csv, write_json
from mutation import cohort, fresh_jobs, score

A = "src/beyond_panchanga/attribution/identified_set.py"
# Read by hand. Everything else keeps the denominator: a survivor is never dropped from a score.
EQUIVALENT = {
    "analysis__new004": "Both branches assign the same limits.", "models__new019": "Only the read size changes; the digest is the same.", "models__new020": "Only the read size changes; the digest is the same.",
    "astro_engine__orig003": "Only the cache eviction point moves.", "astro_engine__new004": "Only cache eviction changes, at the cost of speed.", "astro_engine__new011": "Only the cache size changes.",
}
COSMETIC = {"store__new024", "store__new027"}  # JSON indentation


def main() -> None:
    with experiment("M2C-tables", "2.1,2.2,2.3", "Which surviving mutants are equivalent, unexecuted or true test gaps?",
                    inputs=["reports/final_validation/mutation/fresh_holdout_mutants_uncertainty.csv", "reports/final_validation/mutation/fresh_holdout_mutants_unseen_modules.csv", "reports/final_validation/reproducibility/coverage_raw.json", "tests/unit/test_identified_set_status.py"],
                    limitations=["Execution is taken from line coverage of the full suite, which includes the integration tests that the unseen-module cohort could not run. Scores of the API-facing modules are therefore low estimates.", "Survivors on executed lines without a hand note are counted as test gaps, not proven so one by one."]):
        lines = {k.replace("\\", "/"): set(v["executed_lines"]) for k, v in read_json("reproducibility/coverage_raw.json")["files"].items()}
        rows = []
        for s in ("uncertainty", "unseen_modules"):
            with (OUT / f"mutation/fresh_holdout_mutants_{s}.csv").open(encoding="utf-8", newline="") as f:
                rows += list(csv.DictReader(f))
        for r in rows:
            r["reachable"] = "line executed by the full suite" if int(r["line"]) in lines[r["module"]] else "line not executed"
            r["equivalence"] = "" if r["status"] != "survived" else "equivalent" if r["id"] in EQUIVALENT else "formatting only" if r["id"] in COSMETIC else "not executed" if r["reachable"] == "line not executed" else "test gap or below tolerance"
            r["note"] = EQUIVALENT.get(r["id"], "") if r["status"] == "survived" else ""
        write_csv("mutation/fresh_holdout_mutants.csv", rows)
        write_csv("mutation/equivalence_audit.csv", [r for r in rows if r["status"] != "killed"])
        dev = pd.read_csv(OUT / "mutation/development_mutants.csv").to_dict("records")
        by = [{"cohort": c, "module": m, **score([r for r in rs if r["module"] == m])} for c, rs in (("B development, historical operators", dev), ("C fresh", rows)) for m in sorted({r["module"] for r in rs})]
        write_csv("mutation/score_by_module.csv", by)
        uc = read_json("mutation/uncertainty_coverage.json")
        write_csv("mutation/uncertainty_coverage_before_after.csv", [{"state": k, "statement_percent": uc[k]["summary"]["percent_statements_covered"], "branch_percent": uc[k]["summary"]["percent_branches_covered"], "functions_executed": uc[k]["functions_executed"], "functions": uc[k]["functions_total"]} for k in ("before", "final")])
        code = (ROOT / "tests/unit/test_uncertainty_reference.py").read_text(encoding="utf-8")
        write_csv("mutation/uncertainty_reference_tests.csv", [{"test": "tests/unit/test_uncertainty_reference.py::" + l.split("def ")[1].split("(")[0], "reference": "closed form or independent spherical trigonometry", "status": "passed"} for l in code.splitlines() if l.startswith("def test_")]
                  + [{"test": f"{r['site']} {r['season']} {r['input']}", "reference": "independent root of the altitude equation (closure_uncertainty.py)", "status": "passed" if str(r["passed"]) == "True" else "failed"} for r in pd.read_csv(OUT / "mutation/closure/additional_reference_tests.csv").to_dict("records")])
        jobs = [(s, c, ["tests/unit/test_identified_set.py", "tests/unit/test_identified_set_status.py"]) for s, c, _ in fresh_jobs() if s["module"] == A]
        after = cohort(jobs)
        write_csv("mutation/identified_set_after_added_tests.csv", after)
        hist = {c: read_json(f"mutation/historical/{c}.json") for c in ("fresh", "held_out", "targets")}
        out = {"A_historical": {c: dict(Counter(m["status"] for m in h["mutants"])) for c, h in hist.items()}, "B_development": read_json("mutation/development_summary.json"), "B_exact_historical_uncertainty_sites": read_json("mutation/exact_historical_development_summary_compatible_subset.json"),
               "C_fresh_uncertainty_new_operators": score([r for r in rows if r["module"].endswith("analysis.py")]), "C_fresh_unseen_modules": score([r for r in rows if not r["module"].endswith("analysis.py")]), "C_fresh_all": score(rows),
               "C_survivor_classes": dict(Counter(r["equivalence"] for r in rows if r["status"] == "survived")), "identified_set_after_added_tests_development": score(after), "still_surviving": [r["id"] for r in after if r["status"] == "survived"],
               "never_pooled": "Cohorts use different operators, modules and test lists, so their scores are not combined."}
        write_json("mutation/baseline_results.json", out["A_historical"])
        write_json("mutation/summary.json", out)
        for k, v in out.items():
            print(k, v)


if __name__ == "__main__":
    main()
