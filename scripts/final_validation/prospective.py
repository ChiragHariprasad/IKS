"""Task 1.5: frozen verifier, then every unseen fix of a fixed selection rule, run on the original programs.

python prospective.py freeze | run
"""
from __future__ import annotations

import json
import pickle
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone

import numpy as np
from common import CACHE, OUT, ROOT, experiment, git, read_json, sha, write_csv, write_json
from faultlib import Replay, context
from scipy.interpolate import CubicSpline
from upstream import EXT, POPULATIONS, TRONDHEIM, UJJAIN, External, differ, extract, metamorphic_flags, property_flags, run, structural_flags
from upstream import strengthened_by_day

import beyond_panchanga.time.scales as ts

REPO = "bdsatish/drik-panchanga"
DEV = "a43773e8"  # post-fix version of the last commit in the original corpus
CORPUS = ("7763a22", "e201c26", "b826fb2", "144f5d1", "a43773e")
FROZEN = ["src/beyond_panchanga/verification/contracts.py", "scripts/run_fault_study.py", "scripts/final_validation/faultlib.py", "scripts/final_validation/upstream.py",
          "scripts/final_validation/upstream_runner.py", "scripts/final_validation/prospective.py"]
D = "verification/prospective/"


def reference(station) -> Replay:
    """Astronomy Engine with the program's declared conventions: Hindu rising (0'), True Citra, amanta months."""
    path = CACHE / "true_citra.pkl"
    if not path.exists():
        from run_blackbox_attribution import Library
        lib = Library()
        t = np.arange(2460300.5, 2461500.5, 0.5)
        path.write_bytes(pickle.dumps(CubicSpline(t, lib.ayanamsa("True Citra", t + 69.184 / 86400))))
    _, ae, _ = context()
    return Replay(ae, pickle.loads(path.read_bytes()), POPULATIONS["ujjain_saka1946"][1] + np.arange(365), {"alt": 0.0, "station": station[:2]}, vara0=4)


def against_reference(a: External, r: Replay, event_s, rise_s):
    """(flags, largest event and horizon differences) of a program against the independent engine."""
    ev, hz = 0.0, float(np.nanmax(np.abs(np.r_[a.rise - r.rise, a.set - r.set])) * 86400)
    bad = ~(np.abs(a.rise - r.rise) * 86400 <= rise_s) | ~(np.abs(a.set - r.set) * 86400 <= rise_s) | (a.vara != r.vara) | (a.month != r.month)
    for k in ("tithi", "nakshatra", "yoga", "karana"):
        bad |= a.index[k] != r.index[k]
        for d, (x, y) in enumerate(zip(a.ends[k], r.ends[k])):
            if k == "karana":
                x, y = x[:1], y[:1]
            if len(x) == len(y) and len(x):
                gap = float(np.max(np.abs(x - y)) * 86400)
                ev = max(ev, gap)
                bad[d] |= gap > event_s
            else:
                bad[d] |= len(x) != len(y)
    return bad, ev, hz


def golden_flags(a: External, tol: float) -> np.ndarray:
    """IMD prints Tithi endings, which depend on no convention and no place; the weekday as well."""
    days = json.loads((ROOT / "data/golden_vectors/imd_1946_heldout.json").read_text(encoding="utf-8"))["daily"][:365]
    printed = np.array([a.jd0[k] + (h - 5.5) / 24 for k, d in enumerate(days) for h in d["tithi_end_ist_hours"]])
    bad = a.vara != np.array([(d["vara_index"] + 1) % 7 for d in days])
    for d, x in enumerate(a.ends["tithi"]):
        bad[d] |= any(np.min(np.abs(printed - t)) * 86400 > tol for t in x if printed[0] <= t <= printed[-1])
    return bad


def evaluate(rev: str, bound: dict) -> dict:
    out = {}
    for pop, (station, _, n) in POPULATIONS.items():
        a = External(run(REPO, rev, pop), station[2])
        f = {"property": property_flags(a), "structural": np.any(list(structural_flags(a).values()), axis=0), "metamorphic": metamorphic_flags(a, External(run(REPO, rev, pop, dlon=5.0), station[2]))}
        if pop.endswith("saka1946"):
            f["differential"] = against_reference(a, reference(station), bound["event_s"], bound["horizon_s"][pop])[0]
        if pop == "ujjain_saka1946":
            f["golden"] = golden_flags(a, bound["golden_s"])
        p = External(run(REPO, rev, pop, purnimanta=True), station[2], purnimanta=True)
        f["structural"] |= np.any(list(structural_flags(p).values()), axis=0)
        f["property"] |= property_flags(p)
        out[pop] = {"layers": f, "almanac": a, "purnimanta": p, "rules": sorted({r for b in strengthened_by_day(a) for r in b} | {k for k, v in structural_flags(a).items() if v.any()})}
    return out


def freeze() -> None:
    if (OUT / D / "freeze_manifest.json").exists():
        raise SystemExit("already frozen")
    bound = {"event_s": 0.0, "horizon_s": {}, "golden_s": 0.0}
    for pop, st in (("ujjain_saka1946", UJJAIN), ("trondheim_saka1946", TRONDHEIM)):
        a = External(run(REPO, DEV, pop), st[2])
        _, ev, hz = against_reference(a, reference(st), 1e9, 1e9)
        bound["event_s"], bound["horizon_s"][pop] = max(bound["event_s"], 1.25 * ev), 1.25 * hz
    bound["golden_s"] = 60.0
    clean = {p: {k: int(v.sum()) for k, v in e["layers"].items()} for p, e in evaluate(DEV, bound).items()}
    for f in FROZEN:
        (OUT / D / "frozen_source").mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / f, OUT / D / "frozen_source" / f.split("/")[-1])
    write_json(D + "freeze_manifest.json", {
        "frozen_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "base_commit": git("rev-parse", "HEAD").strip(), "files": {f: sha(ROOT / f) for f in FROZEN}, "bounds": bound,
        "development_version": f"{REPO} {DEV}", "flagged_days_on_development_version": clean, "populations": {k: {"lat": s[0], "lon": s[1], "tz": s[2], "first_jd": j, "days": n} for k, (s, j, n) in POPULATIONS.items()},
        "selection_rule": "every commit of bdsatish/drik-panchanga since 2026-01-01 whose subject starts with 'fix' (any case) and that changes panchanga.py, except the five commits of the original corpus; none is dropped",
        "second_cohort_rule": "every commit of surendrajat/panchang with subject fix(engine|ephemeris|astro|panchanga), except the two of the original corpus",
        "decision_rule": "a defect is detected by a layer when the pre-fix program is flagged on a day on which the post-fix program is not; it is triggered when the two programs print different day records",
        "disclosure": "Commit subjects of all three projects had been listed on screen before the freeze, to learn whether a cohort existed. No diff, test or message body of a selected commit had been opened, and nothing in the verifier was written in response to them. This is weaker than a fully blind cohort."})
    print(bound, clean)


def upstream_tests(rev: str) -> dict:
    """Run the test modules that a fix changed, as they stand after the fix, against the source before and after it."""
    git_ = lambda *a: subprocess.run(["git", "-C", str(EXT / REPO.replace("/", "_")), *a], capture_output=True, text=True, encoding="utf-8").stdout
    mods = [f for f in git_("diff", "--name-only", f"{rev}~1", rev).split() if re.fullmatch(r"tests/test_\w+\.py", f)]
    out = {"modules": mods}
    if not mods:
        return out | {"fail_before": None, "fail_after": None}
    for tag, src in (("before", f"{rev}~1"), ("after", rev)):
        tree = extract(REPO, src)
        work = EXT / "versions" / f"tests_{rev}_{tag}"
        if not work.exists():
            shutil.copytree(tree, work)
            shutil.rmtree(work / "tests")
            shutil.copytree(extract(REPO, rev) / "tests", work / "tests")
        r = subprocess.run([sys.executable, "-X", "utf8", "-m", "unittest", *[m[:-3].replace("/", ".") for m in mods]], cwd=work, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
        out[f"fail_{tag}"] = sorted(set(re.findall(r"^(?:FAIL|ERROR): (\S+)", r.stderr, re.M)))
        out[f"ran_{tag}"] = int((re.findall(r"^Ran (\d+) test", r.stderr, re.M) or [0])[0])
    return out


def cohort() -> list[tuple[str, str, str]]:
    txt = subprocess.run(["git", "-C", str(EXT / REPO.replace("/", "_")), "log", "--reverse", "--format=%h\t%ad\t%s", "--date=short", "--since=2026-01-01", "-i", "--grep=^fix", "--", "panchanga.py"], capture_output=True, text=True, encoding="utf-8").stdout
    rows = [tuple(x.split("\t")) for x in txt.splitlines()]
    return [r for r in rows if r[2].lower().startswith("fix") and not any(r[0].startswith(c) for c in CORPUS)]


def main() -> None:
    fr = read_json(D + "freeze_manifest.json")
    changed = [f for f, h in fr["files"].items() if sha(ROOT / f) != h]
    if changed:
        raise SystemExit(f"frozen files changed: {changed}")
    with experiment("V15-prospective", "1.5", "What does the frozen verifier detect among unseen fixes, run on the original programs?", inputs=["data/golden_vectors/imd_1946_heldout.json"], frozen=fr["bounds"], tolerances=fr["bounds"],
                    limitations=[fr["disclosure"], "One project supplies this cohort, and it also supplied five of the 13 development defects."]):
        rows, results, layers, blockers = [], [], [], []
        for rev, when, subject in cohort():
            row = {"project": REPO, "commit": rev, "date": when, "subject": subject}
            try:
                t = upstream_tests(rev)
                only_before = sorted(set(t["fail_before"] or []) - set(t["fail_after"] or []))
                row |= {"upstream_tests_changed": t["modules"], "tests_failing_only_before_fix": only_before, "tests_failing_after_fix_here": t["fail_after"]}
            except Exception as e:
                row["upstream_test_error"] = f"{type(e).__name__}: {e}"[:300]
                only_before = []
            try:
                pre, post = evaluate(f"{rev}~1", fr["bounds"]), evaluate(rev, fr["bounds"])
                row["evaluation"] = "Original pre-fix/post-fix execution"
            except Exception as e:
                row["evaluation"] = "Unavailable or blocked"
                blockers.append({"commit": rev, "error": f"{type(e).__name__}: {e}"[:400]})
                rows.append(row)
                continue
            trig, hit = 0, set()
            for pop in POPULATIONS:
                a, b = pre[pop], post[pop]
                d = differ(a["almanac"], b["almanac"], 1.0, 1.0) | differ(a["purnimanta"], b["purnimanta"], 1.0, 1.0)
                trig += int(d.sum())
                results.append({"commit": rev, "population": pop, "days": len(d), "days_with_different_output": int(d.sum()), "program_errors_before": sum("errors" in r for r in a["almanac"].rows), "program_errors_after": sum("errors" in r for r in b["almanac"].rows)})
                for k in a["layers"]:
                    f = a["layers"][k] & ~b["layers"][k]
                    if f.any():
                        hit.add(k)
                    layers.append({"commit": rev, "population": pop, "layer": k, "flagged_before": int(a["layers"][k].sum()), "flagged_after": int(b["layers"][k].sum()), "flagged_only_before": int(f.sum()), "triggered_days": int(d.sum()), "rules": [x for x in a["rules"] if x not in b["rules"]] if k in ("property", "structural") else []})
            row |= {"reproducible_output_consequence": bool(only_before or trig), "triggered_days": trig, "detected_by": sorted(hit), "detected": bool(hit)}
            rows.append(row)
            print(rev, subject[:60], "| tests", len(only_before), "| trig", trig, "|", sorted(hit), flush=True)
        write_csv(D + "external_defects.csv", rows)
        write_csv(D + "original_program_results.csv", results)
        write_csv(D + "layer_results.csv", layers)
        write_json(D + "blockers.json", blockers)




if __name__ == "__main__":
    freeze() if sys.argv[1:] == ["freeze"] else main()
