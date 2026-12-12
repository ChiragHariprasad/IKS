"""Task 2.3 A: rerun a historical mutation cohort in an isolated copy of the baseline tree.

python mutation_rerun.py TREE COHORT OUT   (COHORT: fresh | held_out | targets)
Timeouts are recorded separately; the historical script counted them as kills.
"""
import ast
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

tree, cohort, out = Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3])
sys.path.insert(0, str(tree / "scripts"))
import run_ast_mutation as m  # noqa: E402

COHORTS = {"fresh": (m.FRESH_TARGETS, "held_out"), "held_out": (m.HELD_OUT_TARGETS, "held_out"), "targets": (m.TARGETS, "post_hardening")}


def one(args):
    t = time.perf_counter()
    r = m._eval_single_mutant(*args)
    return r | {"status": "timeout" if r["killed_by"] == "timeout" else r["status"], "seconds": round(time.perf_counter() - t, 1)}


if __name__ == "__main__":
    assert m.ROOT == tree
    paths, mode = COHORTS[cohort]
    src = {p.as_posix(): (tree / p).read_text(encoding="utf-8") for p in paths}
    sites = [s for rel, code in src.items() for s in m._collect_mutation_sites(ast.parse(code), rel)]
    control = m._run_harness(tree / "src", mode)
    if control.returncode:
        raise SystemExit("control run fails: " + control.stdout[-1500:] + control.stderr[-1500:])
    with ProcessPoolExecutor(9) as ex:
        rows = list(ex.map(one, [(s, src, mode) for s in sites]))
    out.write_text(json.dumps({"cohort": cohort, "mode": mode, "timeout_s": m.MUTANT_TIMEOUT_S, "control_returncode": control.returncode, "mutants": rows}, indent=1), encoding="utf-8")
    print(cohort, {s: sum(r["status"] == s for r in rows) for s in ("killed", "survived", "timeout")}, len(rows))
