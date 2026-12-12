"""Phase 2: uncertainty-module coverage, reference tests and three mutation cohorts.

python mutation.py count | coverage | development | freeze | fresh | report
Operators: `orig` are those of scripts/run_ast_mutation.py; `new` were never applied to any module before.
"""
from __future__ import annotations

import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common import CACHE, ROOT, experiment, read_json, sha, write_csv, write_json
from run_ast_mutation import _BINOP_SWAP, _CMP_SWAP

TIMEOUT, WORKERS = 180, 10
U = "src/beyond_panchanga/uncertainty/analysis.py"
NEVER = ["src/beyond_panchanga/" + f for f in ("astronomy/astro_engine.py", "astronomy/factory.py", "verification/metamorphic.py", "provenance/models.py", "provenance/store.py", "benchmark/repro_runner.py", "attribution/identified_set.py")]
U_TESTS = ["tests/unit/test_uncertainty.py", "tests/unit/test_uncertainty_reference.py"]
ALL_TESTS = ["tests/unit", "tests/property", "tests/metamorphic", "tests/golden", "tests/differential"]  # tests/mutation is itself a fault-injection experiment; tests/integration finds data/ from the package path, so it fails in any copy of src
HARNESS = r"""
import sys
from pathlib import Path
src = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(src))
import beyond_panchanga
assert Path(beyond_panchanga.__file__).resolve().is_relative_to(src)
import pytest
class P:
    def pytest_runtest_logreport(self, report):
        if report.failed: print('\nKILLED_BY:' + report.nodeid + '|' + report.when, flush=True)
    def pytest_collectreport(self, report):
        if report.failed: print('\nKILLED_BY:' + report.nodeid + '|collect', flush=True)
rc = pytest.main([*sys.argv[2:], '-q', '-x', '--tb=no', '-p', 'no:cacheprovider'], plugins=[P()])
m = sys.modules.get(MODULE)
assert m is None or Path(m.__file__).resolve().is_relative_to(src)
sys.exit(int(rc))
"""


def sites(code: str, rel: str, family: str) -> list[dict]:
    """Every mutation site as (path of the node in ast.walk order, operator)."""
    tree, out = ast.parse(code), []
    skip = set()
    for n in ast.walk(tree):  # annotations, docstrings and f-string text are not behaviour
        for f in ("annotation", "returns"):
            if getattr(n, f, None) is not None:
                skip |= {id(x) for x in ast.walk(getattr(n, f))}
        if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant):
            skip.add(id(n.value))
        if isinstance(n, ast.JoinedStr):
            skip |= {id(x) for x in ast.walk(n)} if family == "new" else set()
    func = {}
    for fn in ast.walk(tree):
        if isinstance(fn, ast.FunctionDef):
            for x in ast.walk(fn):
                func[id(x)] = fn.name
    for k, n in enumerate(ast.walk(tree)):
        if id(n) in skip or id(n) not in func:
            continue
        ops = []
        if family == "orig":
            if isinstance(n, ast.BinOp) and type(n.op) in _BINOP_SWAP:
                ops.append("binop")
            if isinstance(n, ast.Compare) and len(n.ops) == 1 and type(n.ops[0]) in _CMP_SWAP:
                ops.append("cmp")
        else:
            if isinstance(n, ast.Constant) and type(n.value) in (int, float):
                ops.append("const_plus_one")
            if isinstance(n, ast.Constant) and type(n.value) is bool:
                ops.append("bool_flip")
            if isinstance(n, ast.BoolOp):
                ops.append("and_or")
            if isinstance(n, (ast.If, ast.IfExp, ast.While)):
                ops.append("negate_condition")
            if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
                ops.append("drop_minus")
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("min", "max"):
                ops.append("min_max")
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "abs":
                ops.append("drop_abs")
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Pow):
                ops.append("pow_to_mult")
        for o in ops:
            out.append({"id": f"{Path(rel).stem}__{family}{len(out):03d}", "module": rel, "function": func[id(n)], "line": getattr(n, "lineno", 0), "operator": o, "node": k, "original": ast.unparse(n.test if o == "negate_condition" else n)[:160]})
    return out


def mutate(code: str, site: dict) -> tuple[str, str]:
    tree = ast.parse(code)
    n = list(ast.walk(tree))[site["node"]]
    o = site["operator"]
    new = n
    if o == "binop":
        n.op = _BINOP_SWAP[type(n.op)]()
    elif o == "cmp":
        n.ops[0] = _CMP_SWAP[type(n.ops[0])]()
    elif o == "const_plus_one":
        n.value = n.value + 1
    elif o == "bool_flip":
        n.value = not n.value
    elif o == "and_or":
        n.op = ast.Or() if isinstance(n.op, ast.And) else ast.And()
    elif o == "negate_condition":
        n.test = new = ast.UnaryOp(op=ast.Not(), operand=n.test)
    elif o == "drop_minus":
        n.op = ast.UAdd()
    elif o == "min_max":
        n.func.id = "max" if n.func.id == "min" else "min"
    elif o == "drop_abs":
        n.func.id = "float"
    elif o == "pow_to_mult":
        n.op = ast.Mult()
    ast.fix_missing_locations(tree)
    return ast.unparse(tree), ast.unparse(new)[:160]


def run_tests(src: Path, tests: list[str], module: str) -> tuple[str, str, float]:
    t = time.perf_counter()
    name = module.removeprefix("src/").removesuffix(".py").replace("/", ".")
    try:
        r = subprocess.run([sys.executable, "-c", HARNESS.replace("MODULE", repr(name)), str(src), *tests], cwd=ROOT, env=os.environ | {"PYTHONPATH": str(src), "PYTHONIOENCODING": "utf-8"}, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return "timeout", "", TIMEOUT
    sec = round(time.perf_counter() - t, 1)
    hit = re.search(r"^KILLED_BY:(.*)$", r.stdout, re.M)
    if r.returncode == 0:
        return "survived", "", sec
    if hit:
        return "killed", hit.group(1), sec
    if "beyond_panchanga" in r.stderr and "Error" in r.stderr:
        return "killed", "import of the mutated module fails", sec
    return "invalid", (r.stdout + r.stderr)[-300:], sec


def evaluate(site: dict, code: str, tests: list[str]) -> dict:
    new, text = mutate(code, site)
    row = {k: v for k, v in site.items() if k != "node"} | {"mutated": text}
    if ast.dump(ast.parse(new)) == ast.dump(ast.parse(code)):
        return row | {"status": "invalid", "killing_test": "no change", "seconds": 0}
    with tempfile.TemporaryDirectory(prefix="fv_mut_", ignore_cleanup_errors=True) as d:
        src = Path(d) / "src"
        shutil.copytree(ROOT / "src", src, ignore=shutil.ignore_patterns("__pycache__"))
        (Path(d) / site["module"]).write_text(new, encoding="utf-8")
        # relative paths inside the package resolve through beyond_panchanga.__file__, so the data tree must be reachable
        st, by, sec = run_tests(src, tests, site["module"])
    return row | {"status": st, "killing_test": by, "seconds": sec}


def cohort(jobs: list[tuple[dict, str, list[str]]]) -> list[dict]:
    done = []
    with ThreadPoolExecutor(WORKERS) as ex:
        for r in ex.map(lambda j: evaluate(*j), jobs):
            done.append(r)
            if len(done) % 25 == 0:
                print(len(done), "/", len(jobs), Counter(x["status"] for x in done), flush=True)
    return done


def control(tests, module):
    with tempfile.TemporaryDirectory(prefix="fv_ctl_", ignore_cleanup_errors=True) as d:  # the same kind of copy that every mutant runs in
        shutil.copytree(ROOT / "src", Path(d) / "src", ignore=shutil.ignore_patterns("__pycache__"))
        st, by, sec = run_tests(Path(d) / "src", tests, module)
    if st != "survived":
        raise SystemExit(f"control fails: {st} {by}")
    return sec


def score(rows) -> dict:
    c = Counter(r["status"] for r in rows)
    n = c["killed"] + c["survived"]
    return dict(c) | {"mutants": len(rows), "score_killed_over_killed_plus_survived": c["killed"] / n if n else None}


def development() -> None:
    code = (ROOT / U).read_text(encoding="utf-8")
    old = {(s["function"], s["operator"], s["original"]) for s in sites((CACHE / "analysis_original.py").read_text(encoding="utf-8"), U, "orig")}
    with experiment("M2B-development", "2.3B", "What does the current uncertainty suite detect under the historical mutation operators?", frozen={"operators": "those of scripts/run_ast_mutation.py", "timeout_s": TIMEOUT},
                    limitations=["Development cohort: historical survivors were known when the tests were written.", "Mutants are enumerated on current source. Matching historical sites by function, operator and expression is an approximate correspondence."]) as m:
        s = sites(code, U, "orig")
        m["control_seconds"] = control(U_TESTS, U)
        before = {r["id"]: r for r in cohort([(x, code, U_TESTS[:1]) for x in s])}
        after = cohort([(x, code, U_TESTS) for x in s])
        write_csv("mutation/development_mutants.csv", [r | {"matches_historical_site_signature": (r["function"], r["operator"], r["original"]) in old, "status_existing_uncertainty_tests_only": before[r["id"]]["status"], "reachable": "not independently measured"} for r in after])
        write_json("mutation/development_summary.json", {"existing_uncertainty_tests_only": score(before.values()), "strengthened": score(after)})
        print(score(before.values()), score(after))


def fresh_jobs():
    jobs = []
    for f in [U, *NEVER]:
        code = (ROOT / f).read_text(encoding="utf-8")
        for fam in (["new"] if f == U else ["orig", "new"]):
            jobs += [(s, code, U_TESTS if f == U else ALL_TESTS) for s in sites(code, f, fam)]
    return jobs


def freeze() -> None:
    files = sorted(p for p in (ROOT / "tests").rglob("*.py"))
    write_json("mutation/freeze_manifest.json", {"tests": {p.relative_to(ROOT).as_posix(): sha(p) for p in files}, "targets": {f: sha(ROOT / f) for f in [U, *NEVER]}, "operators_new": ["const_plus_one", "bool_flip", "and_or", "negate_condition", "drop_minus", "min_max", "drop_abs", "pow_to_mult"],
                                                 "rule": "all sites, no sampling; no test may change until fresh_holdout_mutants.csv is written", "mutants": Counter(s["module"] for s, _, _ in fresh_jobs())})


def fresh(uncertainty_only: bool = False, never_only: bool = False) -> None:
    fr = read_json("mutation/freeze_manifest.json")
    bad = [f for f, h in (fr["tests"] | fr["targets"]).items() if sha(ROOT / f) != h]
    if bad:
        raise SystemExit(f"changed since the freeze: {bad}")
    jobs = [job for job in fresh_jobs() if (job[0]["module"] == U if uncertainty_only else job[0]["module"] != U if never_only else True)]
    suffix = "_uncertainty" if uncertainty_only else "_unseen_modules" if never_only else ""
    with experiment("M2C-fresh" + suffix, "2.3C", "What share of never-seen mutants does the frozen suite kill?",
                    frozen=fr | {"scope": "all new uncertainty sites" if uncertainty_only else "all frozen sites"},
                    limitations=["The same author wrote the operators and the tests. The uncertainty module itself was known; only its mutants are new."]) as m:
        m["control_seconds"] = control(U_TESTS, U) if uncertainty_only else control(ALL_TESTS, NEVER[0])
        rows = cohort(jobs)
        write_csv(f"mutation/fresh_holdout_mutants{suffix}.csv", [
            r | {"cohort": "uncertainty, new operators" if r["module"] == U else "module never mutated before",
                 "reachable": "not independently measured", "equivalence": "not adjudicated"} for r in rows
        ])
        write_json(f"mutation/fresh_summary{suffix}.json", score(rows))
        print(score(rows))


if __name__ == "__main__":
    if sys.argv[1] == "count":
        print(Counter((s["module"], s["id"].split("__")[1][:3]) for s, _, _ in fresh_jobs()), control(ALL_TESTS, NEVER[0]), control(U_TESTS, U), len(sites((ROOT / U).read_text(encoding="utf-8"), U, "orig")))
    else:
        {"development": development, "freeze": freeze, "fresh": fresh, "fresh-uncertainty": lambda: fresh(True), "fresh-unseen": lambda: fresh(never_only=True)}[sys.argv[1]]()
