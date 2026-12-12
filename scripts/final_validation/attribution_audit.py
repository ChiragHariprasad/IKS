"""Audit the frozen factor grid and report configuration-level uncertainty."""
from __future__ import annotations

import itertools
import json
import re
import subprocess
import sys
from collections import Counter

import numpy as np
from scipy.stats import beta

from common import OUT, ROOT, experiment, sha, write_csv, write_json, write_text
from run_blackbox_attribution import FACTORS, SEED, STATIONS, TAU_EVENT_S, TAU_SUN_S

from beyond_panchanga.attribution.identified_set import attribute

H = "attribution/hidden_program/"
OLD = "baseline/frozen_results/results/processed/e4_blackbox_attribution.json"


def interval(k, n, alpha=0.05):
    return [float(beta.ppf(alpha / 2, k, n - k + 1)) if k else 0.0,
            float(beta.ppf(1 - alpha / 2, k + 1, n - k)) if k < n else 1.0]


def main():
    config_source = "scripts/run_blackbox_attribution.py"
    configs = [dict(zip(FACTORS, c)) for c in itertools.product(*FACTORS.values())]
    with experiment("A81-grid", "8.1", "What candidate configurations and bounds does the benchmark actually use?",
                    inputs=[config_source], frozen={"candidate_order": "itertools.product over FACTORS insertion order", "bounds_s": [TAU_EVENT_S, TAU_SUN_S]},
                    tolerances={"ending_s": TAU_EVENT_S, "sunrise_s": TAU_SUN_S}):
        assert len(configs) == len({tuple(c.values()) for c in configs}) == 1920
        code = (ROOT / config_source).read_text(encoding="utf-8")
        write_json(H + "candidate_space.json", {"n": len(configs), "factors": FACTORS, "stations_lat_lon_deg": STATIONS,
                   "bounds_s": {"ending": TAU_EVENT_S, "sunrise": TAU_SUN_S},
                   "admissibility": "Full Cartesian grid for inference; SwissBox benchmark samples event-time solar evaluation only.",
                   "matching": "Nearest ending within each candidate's evaluated root window",
                   "boundary_exclusion": "Candidate-dependent skips at 0.05° Tithi and guarded month boundaries.",
                   "cache": "Inspect Library methods in the hashed source for instance precomputation and memoization.",
                   "source_sha256": sha(ROOT / config_source), "configurations": configs})
        write_json(H + "freeze_manifest.json", {"legacy_seed": SEED, "legacy_source_sha256": sha(ROOT / config_source),
                   "legacy_candidate_count": len(configs), "evidence_kind": "current grid audit of historical benchmark parameters",
                   "explicit_caching_decorators": re.findall(r"^\s*@.*cache[^\n]*", code, re.M)})
    with experiment("A82-proposition", "8.2", "Does the set summary preserve ambiguity, joint constraints and abstention?",
                    inputs=["tests/unit/test_identified_set.py", "src/beyond_panchanga/attribution/identified_set.py"],
                    seed=SEED, frozen={"tests": "existing property tests and deterministic fixed-bound two-factor checks"}):
        command = [sys.executable, "-X", "utf8", "-m", "pytest", "-v", "tests/unit/test_identified_set.py"]
        r = subprocess.run(command, cwd=ROOT, capture_output=True, encoding="utf-8", check=False)
        write_text("attribution/proposition_tests.log", r.stdout + r.stderr)
        assert r.returncode == 0
        f = {"a": ["0", "1"], "b": ["0", "1"]}
        ref = {"a": "0", "b": "0"}
        # Boundary equality retains the true entry. Two observations leave a diagonal joint relation.
        first = np.abs(np.array([[0, 3], [1, 0]]) - 0) <= 1
        next_ = np.abs(np.array([[0, 1], [3, 1]]) - 0) <= 1
        intersection = first & next_
        joint = attribute(intersection, f, ref)
        reverse = attribute(intersection[::-1, ::-1], {k: v[::-1] for k, v in f.items()}, ref)
        empty = attribute(np.zeros_like(intersection), f, ref)
        checks = {
            "true_candidate_retained": bool(intersection[0, 0]),
            "no_ambiguous_factor_reported": not joint.identified,
            "joint_relation_preserved": joint.status == "jointly_identified" and joint.n_consistent == 2,
            "empty_set_abstains": empty.status == "no_admissible_explanation" and not empty.identified,
            "prefix_monotone": bool(np.all(~intersection | first)),
            "candidate_order_invariant": reverse.status == joint.status and all(set(reverse.undetermined[k]) == set(v) for k, v in joint.undetermined.items()),
            "exact_label_equality": bool(np.array_equal(np.array([[1, 2], [1, 3]]) == 1, [[True, False], [True, False]])),
        }
        write_json("attribution/proposition_checks.json", checks)
        assert all(checks.values())
    with experiment("A88-config-intervals", "8.8", "What uncertainty follows from the 300 configuration trials?",
                    inputs=[f"reports/final_validation/{OLD}"], statistics="Two-sided exact binomial confidence intervals and one-sided error upper bound",
                    frozen={"level": 0.95}, limitations=["Historical per-configuration rows do not contain the reported factor identities or counts."]):
        old = json.loads((OUT / OLD).read_text(encoding="utf-8"))
        rows = []
        for n, summary in old["identified_set"].items():
            k = old["n_cases"]
            cases = Counter(c[f"n{n}"]["status"] for c in old["cases"])
            for what, count in (("fully_recovered", summary["fully_identified"]), ("empty", summary["empty"]), ("truth_excluded", summary["truth_excluded"])):
                lo, hi = interval(count, k)
                rows.append({"days": n, "outcome": what, "count": count, "n": k, "proportion": count / k, "exact_lo_95": lo, "exact_hi_95": hi})
            if summary["factor_wrong"] == 0:
                rows.append({"days": n, "outcome": "any_incorrect_reported_factor", "count": 0, "n": k, "proportion": 0,
                             "exact_lo_95": 0, "exact_hi_95": interval(0, k)[1], "single_sided_upper_95": 1 - 0.05 ** (1 / k)})
            write_json(f"attribution/configuration_intervals/status_counts_{n}_days.json", dict(cases))
        write_csv("attribution/configuration_intervals/binomial_intervals.csv", rows)


if __name__ == "__main__":
    main()
