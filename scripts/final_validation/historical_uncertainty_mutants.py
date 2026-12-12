"""Test the exact 130 historical uncertainty mutants with the current reference suite."""
from __future__ import annotations

import ast
import json
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common import CACHE, ROOT, experiment, write_csv, write_json
from mutation import U, U_TESTS, WORKERS, run_tests, score
from run_ast_mutation import _apply_mutation, _collect_mutation_sites

H = "tmp/final_validation_cache/mut_fresh.json"
OLD = "tmp/final_validation_cache/analysis_original.py"


def prepare(tree, text):
    src = tree / "src"
    shutil.copytree(ROOT / "src", src, ignore=shutil.ignore_patterns("__pycache__"))
    (tree / U).write_text(text, encoding="utf-8")
    return src


def main(compatible=False):
    code = (ROOT / OLD).read_text(encoding="utf-8")
    past = json.loads((ROOT / H).read_text(encoding="utf-8"))["mutants"]
    past = [r for r in past if r["file"] == U]
    sites = _collect_mutation_sites(ast.parse(code), U)
    assert len(sites) == len(past) == 130
    assert all(all(a[k] == b[k] for k in a) for a, b in zip(sites, past))
    tests = U_TESTS + (["-k", "not test_zero_and_invalid_coordinate_uncertainty"] if compatible else [])
    suffix = "_compatible_subset" if compatible else ""
    with experiment("M2B-exact-historical-sites" + suffix, "2.3B", "Do current reference tests detect the exact historic 130 uncertainty mutations?",
                    inputs=[H, OLD, "scripts/run_ast_mutation.py", *U_TESTS],
                    frozen={"cohort": "all 130 uncertainty sites, exact cached original source and legacy AST operator map",
                            "test_selection": tests}, limitations=["Survivor-guided development because the sites were historically inspected.",
                            "The compatible-subset round excludes a test only after the exact historical source failed its unmutated control."]) as m:
        with tempfile.TemporaryDirectory(prefix="fv_hist_controls_", dir=CACHE) as directory:
            src = prepare(Path(directory), code)
            status, by, seconds = run_tests(src, tests, U)
        m["control"] = {"status": status, "test": by, "seconds": seconds}
        if status != "survived":
            write_json(f"mutation/exact_historical_development_summary{suffix}.json", {
                "result": "control failed on the historical source", "control": m["control"], "tested_mutants": 0})
            raise RuntimeError("The unmutated historical source did not pass the current suite")

        def one(site):
            code_after = _apply_mutation(code, site["index_in_ast"])
            with tempfile.TemporaryDirectory(prefix="fv_hist_mut_", dir=CACHE, ignore_cleanup_errors=True) as directory:
                src = prepare(Path(directory), code_after)
                status, by, seconds = run_tests(src, tests, U)
            return site | {"status": status, "killing_test": by, "seconds": seconds,
                           "reachability": "not independently measured", "equivalence": "not adjudicated"}

        with ThreadPoolExecutor(WORKERS) as pool:
            results = list(pool.map(one, sites))
        historical = {s["id"]: s for s in past}
        write_csv(f"mutation/exact_historical_development_mutants{suffix}.csv", [
            r | {"historical_status": historical[r["id"]]["status"]} for r in results])
        write_json(f"mutation/exact_historical_development_summary{suffix}.json", {"baseline": score(past), "strengthened": score(results)})


if __name__ == "__main__":
    main(sys.argv[1:] == ["--compatible"])
