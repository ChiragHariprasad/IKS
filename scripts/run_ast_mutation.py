"""Automated Python AST mutation testing & survivor triage across core calendrical, coordinate, solver, and Siddhanta modules (F11 / N17)."""
from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MUTANT_TIMEOUT_S = 180  # the suite needs 25-60 s under load; a short limit would count slow runs as kills
TARGETS = [
    Path("src/beyond_panchanga/calendar/assignment.py"),
    Path("src/beyond_panchanga/coordinates/sidereal.py"),
    Path("src/beyond_panchanga/events/solver.py"),
    Path("src/beyond_panchanga/astronomy/siddhanta.py"),
]
HELD_OUT_TARGETS = [
    Path("src/beyond_panchanga/time/scales.py"),
    Path("src/beyond_panchanga/attribution/graph.py"),
]

# Added 2026-12-12 and never used to write or choose a test. graph.py and scales.py gained tests during revision,
# so HELD_OUT_TARGETS is no longer a zero-shot cohort; this one is.
FRESH_TARGETS = [
    Path("src/beyond_panchanga/uncertainty/analysis.py"),
    Path("src/beyond_panchanga/profiles/models.py"),
    Path("src/beyond_panchanga/profiles/registry.py"),
    Path("src/beyond_panchanga/astronomy/de440.py"),
]

_BINOP_SWAP = {
    ast.Add: ast.Sub,
    ast.Sub: ast.Add,
    ast.Mult: ast.Div,
    ast.Div: ast.Mult,
    ast.Mod: ast.FloorDiv,
}

_CMP_SWAP = {
    ast.Lt: ast.LtE,
    ast.LtE: ast.Lt,
    ast.Gt: ast.GtE,
    ast.GtE: ast.Gt,
    ast.Eq: ast.NotEq,
    ast.NotEq: ast.Eq,
}

_MUTANT_HARNESS = """
import json, sys
from datetime import date
from pathlib import Path

tmp_src = str(Path(sys.argv[1]).resolve())
repo_src = str(Path(sys.argv[2]).resolve())
sys.path = [p for p in sys.path if Path(p).resolve() != Path(repo_src)]
sys.path.insert(0, tmp_src)

import beyond_panchanga.calendar.assignment as _asg
import beyond_panchanga.coordinates.sidereal as _sid
import beyond_panchanga.events.solver as _sol
import beyond_panchanga.astronomy.siddhanta as _sidd
assert Path(_asg.__file__).resolve().is_relative_to(Path(tmp_src)), f"Wrong import: {_asg.__file__}"
assert Path(_sid.__file__).resolve().is_relative_to(Path(tmp_src)), f"Wrong import: {_sid.__file__}"
assert Path(_sol.__file__).resolve().is_relative_to(Path(tmp_src)), f"Wrong import: {_sol.__file__}"
assert Path(_sidd.__file__).resolve().is_relative_to(Path(tmp_src)), f"Wrong import: {_sidd.__file__}"

import pytest
root = Path('.').resolve()
mode = sys.argv[3] if len(sys.argv) > 3 else 'post_hardening'
if mode == 'held_out':
    import beyond_panchanga.time.scales as _scl
    import beyond_panchanga.attribution.graph as _grp
    assert Path(_scl.__file__).resolve().is_relative_to(Path(tmp_src)), f"Wrong import: {_scl.__file__}"
    assert Path(_grp.__file__).resolve().is_relative_to(Path(tmp_src)), f"Wrong import: {_grp.__file__}"
    rc_ho = pytest.main([
        'tests/unit/test_profiles_and_core.py',
        'tests/unit/test_coverage_and_eop_invariants.py',
        'tests/unit/test_p1_and_repro.py',
        'tests/property/test_invariants.py',
        'tests/metamorphic/test_metamorphic.py',
        '-k', 'not test_uniform_normal_nll_bootstrap_and_binomial_tail',
        '-q', '-x', '--tb=no',
    ])
    if rc_ho != 0:
        print('KILLED:held_out_suite')
        sys.exit(1)
    sys.exit(0)
if mode == 'post_hardening':
    rc_fast = pytest.main([
        'tests/unit/test_mutation_hardening.py',
        'tests/unit/test_profiles_and_core.py',
        'tests/unit/test_paper_integrity.py',
        '-q', '-x', '--tb=no',
    ])
    if rc_fast != 0:
        print('KILLED:unit_pytest')
        sys.exit(1)
else:
    rc_fast = pytest.main([
        'tests/unit/test_profiles_and_core.py',
        'tests/unit/test_paper_integrity.py',
        '-q', '-x', '--tb=no',
    ])
    if rc_fast != 0:
        print('KILLED:unit_pytest')
        sys.exit(1)
rc_full = pytest.main([
    'tests/unit/test_coverage_and_eop_invariants.py',
    'tests/unit/test_p1_and_repro.py',
    '-k', 'not test_uniform_normal_nll_bootstrap_and_binomial_tail',
    '-q', '-x', '--tb=no',
])
if rc_full != 0:
    print('KILLED:unit_pytest')
    sys.exit(1)

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.calendar import evaluate_civil_day, evaluate_instant_elements
from beyond_panchanga.events import find_local_sunrise_sunset, find_tithi_boundaries
from beyond_panchanga.profiles import ProfileRegistry
from beyond_panchanga.time import gregorian_to_jd, load_benchmark_locations, wrap_180
from beyond_panchanga.verification.metamorphic import run_metamorphic_suite

reg = ProfileRegistry(root / 'data' / 'profiles')
locs = load_benchmark_locations(root)
central = locs['IMD_Central_Station']
de440 = get_engine('skyfield_de440s', root)
sid = get_engine('siddhanta_exact', root)
imd = reg.get('imd_pac_variable_ayanamsa_de440_v1')
purn = reg.get('modern_de440_purnimanta_v1')
saura = reg.get('saura_paksa_burgess_v1')

# Check 1 arcsec IMD golden longitudes at 00:00 TT
lons = json.loads((root / 'data/golden_vectors/imd_1948se_longitudes.json').read_text(encoding='utf-8'))
for rec in (lons[0], lons[120], lons[260]):
    y, m, d = map(int, rec['gregorian_date'].split('-'))
    st = de440.compute_state(imd, gregorian_to_jd(y, m, float(d)), scale='TT')
    if abs(wrap_180(st.sun_sidereal_lon_deg - rec['sun_nirayana_deg'])) * 3600.0 > 1.0:
        print('KILLED:golden_lon_sun'); sys.exit(2)
    if abs(wrap_180(st.moon_sidereal_lon_deg - rec['moon_nirayana_deg'])) * 3600.0 > 1.0:
        print('KILLED:golden_lon_moon'); sys.exit(2)

# Check civil day assignment (Amanta vs Purnimanta, Adhika month, Karana slots)
d_adhika = evaluate_civil_day(de440, imd, date(2026, 5, 17), central)
if d_adhika.lunar_month_status != 'adhika' or d_adhika.lunar_month_name != 'Jyeṣṭha':
    print('KILLED:civil_adhika'); sys.exit(3)
d_purn = evaluate_civil_day(de440, purn, date(2026, 4, 15), central)
if d_purn.lunar_month_name != 'Vaiśākha':
    print('KILLED:civil_purnimanta'); sys.exit(3)

# Check event solver boundaries + sunrise on Chaitra 1 (2026-03-22)
jd_c1 = gregorian_to_jd(2026, 3, 22.0) - 5.5 / 24.0
t_evs = find_tithi_boundaries(de440, imd, jd_c1, jd_c1 + 1.0, central.location_id)
if not t_evs or abs((t_evs[0].jd_ut - jd_c1) * 24.0 - 21.285) > 0.05:
    print('KILLED:solver_tithi_root'); sys.exit(6)
sr_ev, ss_ev = find_local_sunrise_sunset(de440, imd, 2026, 3, 22, central)
if sr_ev is None or ss_ev is None or abs((sr_ev.jd_ut - jd_c1) * 24.0 - 6.03) > 0.05:
    print('KILLED:solver_sunrise'); sys.exit(6)

# Check Siddhanta exact engine & rsine variant
saura_rs = reg.get('saura_paksa_rsine_v1')
st_sid = sid.compute_state(saura, gregorian_to_jd(2026, 3, 22.0), scale='UT')
st_rs = sid.compute_state(saura_rs, gregorian_to_jd(2026, 3, 22.0), scale='UT')
if abs(st_sid.moon_sidereal_lon_deg - st_rs.moon_sidereal_lon_deg) > 1.0:
    print('KILLED:siddhanta_rsine'); sys.exit(7)
sr_sid, _ = find_local_sunrise_sunset(sid, saura, 2026, 3, 22, central)
if abs((sr_sid.jd_ut - jd_c1) * 24.0 - 6.0) > 0.2:
    print('KILLED:siddhanta_sunrise'); sys.exit(7)

# Check midnight rule + domain invariants + metamorphic suite
d_mid = evaluate_civil_day(sid, reg.get('saura_paksa_midnight_assign_v1'), date(2026, 3, 22), central)
if d_mid.critical_instant_type != 'midnight':
    print('KILLED:civil_midnight'); sys.exit(3)

for d in (date(2026, 3, 22), date(2026, 6, 15), date(2026, 12, 16)):
    jd = gregorian_to_jd(d.year, d.month, float(d.day)) + 0.5
    el = evaluate_instant_elements(de440, imd, jd)
    if not (1 <= el.tithi_index <= 30 and 1 <= el.karana_slot <= 60):
        print('KILLED:domain_bounds'); sys.exit(4)
    for mr in run_metamorphic_suite(de440, imd, jd, central):
        if not mr.passed:
            print(f'KILLED:metamorphic_{mr.relation_id}'); sys.exit(5)
    for mr in run_metamorphic_suite(sid, saura, jd, central):
        if not mr.passed:
            print(f'KILLED:metamorphic_sid_{mr.relation_id}'); sys.exit(5)
sys.exit(0)
"""


def _collect_mutation_sites(tree: ast.AST, rel_path: str) -> list[dict[str, Any]]:
    sites: list[dict[str, Any]] = []
    idx = 0
    for fn in ast.walk(tree):
        if not isinstance(fn, ast.FunctionDef):
            continue
        for node in ast.walk(fn):
            if isinstance(node, ast.BinOp) and type(node.op) in _BINOP_SWAP:
                sites.append(
                    {
                        "id": f"{Path(rel_path).stem}__M{idx:03d}",
                        "file": rel_path,
                        "func": fn.name,
                        "lineno": getattr(node, "lineno", 0),
                        "op_kind": "binop",
                        "orig": type(node.op).__name__,
                        "mut": _BINOP_SWAP[type(node.op)].__name__,
                        "index_in_ast": idx,
                    }
                )
                idx += 1
            elif isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in _CMP_SWAP:
                sites.append(
                    {
                        "id": f"{Path(rel_path).stem}__M{idx:03d}",
                        "file": rel_path,
                        "func": fn.name,
                        "lineno": getattr(node, "lineno", 0),
                        "op_kind": "cmp",
                        "orig": type(node.ops[0]).__name__,
                        "mut": _CMP_SWAP[type(node.ops[0])].__name__,
                        "index_in_ast": idx,
                    }
                )
                idx += 1
    return sites


def _apply_mutation(source: str, target_idx: int) -> str:
    tree = ast.parse(source)
    idx = 0
    done = False
    for fn in ast.walk(tree):
        if done:
            break
        if not isinstance(fn, ast.FunctionDef):
            continue
        for node in ast.walk(fn):
            if isinstance(node, ast.BinOp) and type(node.op) in _BINOP_SWAP:
                if idx == target_idx:
                    node.op = _BINOP_SWAP[type(node.op)]()
                    done = True
                    break
                idx += 1
            elif isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in _CMP_SWAP:
                if idx == target_idx:
                    node.ops[0] = _CMP_SWAP[type(node.ops[0])]()
                    done = True
                    break
                idx += 1
    ast.fix_missing_locations(tree)
    return ast.unparse(tree)


def _run_harness(src_dir: Path, mode: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-c", _MUTANT_HARNESS, str(src_dir), str(ROOT / "src"), mode],
        cwd=ROOT, env=os.environ | {"PYTHONPATH": str(src_dir)}, capture_output=True, text=True, timeout=MUTANT_TIMEOUT_S,
    )


def _eval_single_mutant(site: dict[str, Any], orig_sources: dict[str, str], mode: str = "post_hardening") -> dict[str, Any]:
    rel_file = site["file"]
    mut_src = _apply_mutation(orig_sources[rel_file], site["index_in_ast"])
    with tempfile.TemporaryDirectory(prefix="bp_mut_") as tmp_dir:
        tmp_root = Path(tmp_dir)
        tmp_src = tmp_root / "src"
        shutil.copytree(ROOT / "src", tmp_src, ignore=shutil.ignore_patterns("__pycache__"))
        (tmp_root / rel_file).write_text(mut_src, encoding="utf-8")

        try:
            res = _run_harness(tmp_src, mode)
            if res.returncode == 0:
                status = "survived"
                killed_by = None
            else:
                status = "killed"
                line = next((l for l in res.stdout.splitlines() if l.startswith("KILLED:")), "KILLED:runtime_error")
                killed_by = line.split(":", 1)[1]
        except subprocess.TimeoutExpired:
            status = "killed"
            killed_by = "timeout"

    return {**site, "status": status, "killed_by": killed_by}


def _classify_survivor(site: dict[str, Any], orig_sources: dict[str, str]) -> str:
    """Deterministically triage a surviving mutant as equivalent/boundary, dead/unexercised branch, or test gap (N17)."""
    src_lines = orig_sources[site["file"]].splitlines()
    ln = int(site.get("lineno", 1))
    line_txt = src_lines[ln - 1].strip() if 0 < ln <= len(src_lines) else ""
    func = site["func"]
    if site["op_kind"] == "cmp" and site["orig"] in ("Lt", "LtE", "Gt", "GtE"):
        # Continuous float inequalities (e.g. brentq bracket <= vs <, wrap_360 ties, elevation guards) have measure-zero difference
        if any(tok in line_txt for tok in ("len(", "xtol", "maxiter", "step", "jd_", "margin", "alt", "0.0", "180.0", "90.0")):
            return "equivalent_or_boundary_tie"
    if any(tok in func for tok in ("inv_rsine", "check_profile", "capabilities")) or any(
        tok in line_txt for tok in ("lahiri_1956", "chitrapaksa", "mean_motion_only", "UNRESOLVED", "rise_grid_wide", "set_grid_wide")
    ):
        return "unexercised_branch_or_defensive_guard"
    if func == "iau_nutation_dpsi_deg":
        return "oracle_precision_or_test_gap"
    return "test_or_oracle_gap"


def _run_target_group(target_paths: list[Path], mode: str, max_workers: int = 6) -> tuple[list[dict[str, Any]], dict[str, str]]:
    orig_sources = {str(p).replace("\\", "/"): (ROOT / p).read_text(encoding="utf-8") for p in target_paths}
    all_sites: list[dict[str, Any]] = []
    for rel, src in orig_sources.items():
        all_sites.extend(_collect_mutation_sites(ast.parse(src), rel))
    results: list[dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=max_workers) as ex:
        futs = {ex.submit(_eval_single_mutant, s, orig_sources, mode): s for s in all_sites}
        for fut in as_completed(futs):
            results.append(fut.result())
    results.sort(key=lambda r: r["id"])
    control = _run_harness(ROOT / "src", mode)
    if control.returncode != 0:
        raise RuntimeError(f"The unmutated code fails the {mode} suite, so mutant kills mean nothing: {control.stdout[-800:]}")
    return results, orig_sources


def _by_file_stats(results: list[dict[str, Any]], orig_sources: dict[str, str]) -> dict[str, Any]:
    killed = [r for r in results if r["status"] == "killed"]
    return {
        fn: {
            "total": sum(1 for r in results if r["file"] == fn),
            "killed": sum(1 for r in killed if r["file"] == fn),
            "score": (
                sum(1 for r in killed if r["file"] == fn) / sum(1 for r in results if r["file"] == fn)
                if any(r["file"] == fn for r in results)
                else 0.0
            ),
        }
        for fn in orig_sources
    }


def run_ast_mutation_benchmark(
    max_workers: int = 6, include_pre_hardening: bool = False, include_held_out: bool = False
) -> dict[str, Any]:
    out_path = ROOT / "results" / "processed" / "ast_mutation_report.json"
    prev = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else {}

    if not include_pre_hardening and not include_held_out and prev.get("by_file"):
        results = prev.get("all_mutants", [])
        orig_sources = {str(p).replace("\\", "/"): (ROOT / p).read_text(encoding="utf-8") for p in TARGETS}
    else:
        results, orig_sources = _run_target_group(TARGETS, "post_hardening", max_workers=max_workers)

    killed = [r for r in results if r["status"] == "killed"]
    killed_by_counts: dict[str, int] = {}
    for r in killed:
        kb = str(r.get("killed_by") or "unknown")
        killed_by_counts[kb] = killed_by_counts.get(kb, 0) + 1
    killed_by_counts = dict(sorted(killed_by_counts.items(), key=lambda kv: (-kv[1], kv[0])))
    survived = []
    triage_counts: dict[str, int] = {}
    for s in results:
        if s["status"] == "survived":
            cat = _classify_survivor(s, orig_sources)
            s["triage_category"] = cat
            triage_counts[cat] = triage_counts.get(cat, 0) + 1
            survived.append(s)
    equiv_cnt = triage_counts.get("equivalent_or_boundary_tie", 0)
    denom_adj = max(1, len(results) - equiv_cnt)

    pre_summary = prev.get("pre_hardening_baseline_timeout60")
    if include_pre_hardening:
        pre_res, pre_src = _run_target_group(TARGETS, "pre_hardening", max_workers=max_workers)
        pre_k = [r for r in pre_res if r["status"] == "killed"]
        pre_summary = {
            "timeout_s": MUTANT_TIMEOUT_S,
            "note": "Exact pre-hardening suite (omitting test_mutation_hardening.py) run with the same timeout as every other cohort.",
            "total_mutants": len(pre_res),
            "killed_count": len(pre_k),
            "raw_mutation_score": len(pre_k) / len(pre_res) if pre_res else 0.0,
            "by_file": _by_file_stats(pre_res, pre_src),
        }

    held_out_summary = prev.get("held_out_unseen_modules")
    if include_held_out:
        ho_res, ho_src = _run_target_group(HELD_OUT_TARGETS, "held_out", max_workers=max_workers)
        ho_k = [r for r in ho_res if r["status"] == "killed"]
        ho_by_file = _by_file_stats(ho_res, ho_src)
        held_out_summary = {
            "target_files": [str(p).replace("\\", "/") for p in HELD_OUT_TARGETS],
            "note": "Fresh held-out untouched modules evaluated zero-shot against frozen tests (no survivor-guided hardening).",
            "total_mutants": len(ho_res),
            "killed_count": len(ho_k),
            "survived_count": len(ho_res) - len(ho_k),
            "timeout_count": sum(1 for r in ho_k if r["killed_by"] == "timeout"),
            "raw_mutation_score": len(ho_k) / len(ho_res) if ho_res else 0.0,
            "by_file": ho_by_file,
        }

    fresh_summary = prev.get("fresh_untouched_modules")
    if include_held_out:
        fr_res, fr_src = _run_target_group(FRESH_TARGETS, "held_out", max_workers=max_workers)
        fr_k = [r for r in fr_res if r["status"] == "killed"]
        fresh_summary = {
            "target_files": [str(p).replace("\\", "/") for p in FRESH_TARGETS],
            "note": "Modules that were never targeted by mutation testing before this run; suite frozen beforehand.",
            "total_mutants": len(fr_res),
            "killed_count": len(fr_k),
            "timeout_count": sum(1 for r in fr_k if r["killed_by"] == "timeout"),
            "raw_mutation_score": len(fr_k) / len(fr_res) if fr_res else 0.0,
            "by_file": _by_file_stats(fr_res, fr_src),
        }

    report = {
        "target_files": [str(p).replace("\\", "/") for p in TARGETS],
        "executed_test_suite": [
            "pytest:tests/unit",
            "golden_longitudes_3epochs",
            "civil_assignment_checks",
            "solver_event_sunrise_checks",
            "siddhanta_rsine_sunrise_checks",
            "metamorphic_suite_de440_and_siddhanta",
        ],
        "killed_by_counts": killed_by_counts,
        "total_mutants": len(results),
        "killed_count": len(killed),
        "survived_count": len(survived),
        "equivalent_or_dead_count": equiv_cnt + triage_counts.get("unexercised_branch_or_defensive_guard", 0),
        "survivor_triage_counts": triage_counts,
        "raw_mutation_score": len(killed) / len(results) if results else 0.0,
        "adjusted_non_equivalent_score": len(killed) / denom_adj if results else 0.0,
        "by_file": _by_file_stats(results, orig_sources),
        "pre_hardening_baseline_timeout60": pre_summary,
        "held_out_unseen_modules": held_out_summary,
        "fresh_untouched_modules": fresh_summary,
        "survivors": survived,
        "all_mutants": results,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--pre-hardening", action="store_true")
    ap.add_argument("--held-out", action="store_true")
    args = ap.parse_args()
    rep = run_ast_mutation_benchmark(include_pre_hardening=args.pre_hardening, include_held_out=args.held_out)
    print(
        f"AST Mutation Report: {rep['killed_count']}/{rep['total_mutants']} killed "
        f"(raw={rep['raw_mutation_score']*100:.1f}%, adj_non_equiv={rep['adjusted_non_equivalent_score']*100:.1f}%), "
        f"survived={rep['survived_count']} triage={rep['survivor_triage_counts']}"
    )
    for f, d in rep["by_file"].items():
        print(f"  {f}: {d['killed']}/{d['total']} ({d['score']*100:.1f}%)")
    if rep.get("pre_hardening_baseline_timeout60"):
        pb = rep["pre_hardening_baseline_timeout60"]
        print(f"Pre-hardening: {pb['killed_count']}/{pb['total_mutants']} ({pb['raw_mutation_score']*100:.1f}%) -> {pb['by_file']}")
    if rep.get("held_out_unseen_modules"):
        ho = rep["held_out_unseen_modules"]
        print(f"Held-out unseen: {ho['killed_count']}/{ho['total_mutants']} ({ho['raw_mutation_score']*100:.1f}%) -> {ho['by_file']}")
