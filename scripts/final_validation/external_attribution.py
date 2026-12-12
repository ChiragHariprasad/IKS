"""Attribute recorded upstream application output before joining source settings."""
import json
import subprocess
import sys

import numpy as np

from common import ROOT, experiment, sha, write_csv, write_json, write_text
from defects import node_rows
from hidden_program import CachedLibrary
from run_blackbox_attribution import FACTORS, REFERENCE, SHAPE, STATIONS, TAU_EVENT_S, TAU_SUN_S, consistency
from upstream import EXT, RUNNER, extract

from beyond_panchanga.attribution.identified_set import attribute
from beyond_panchanga.time.scales import gregorian_to_jd

NODE_REPO, WEB_REPO = "surendrajat/panchang", "webresh/drik-panchanga"
REVS = {NODE_REPO: "3945f8385d93adf62614373a73ee4cb50b229a09", WEB_REPO: "325c7f37c01131d1a159d9db1cc3a2e70822ee13"}
D, SEED = "attribution/external/", 202612143
FIRST, DAYS = "2026-03-22", 180


def acquire(repo, month, aya):
    lat, lon = STATIONS["ujjain"]
    if repo == NODE_REPO:
        return node_rows(REVS[repo], lat, lon, first=FIRST, n=DAYS, month=month, aya=aya)
    tree = extract(repo, REVS[repo])
    cmd = [sys.executable, "-X", "utf8", str(RUNNER), str(tree), str(lat), str(lon), "5.5", str(gregorian_to_jd(2026, 3, 22)), str(DAYS)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", cwd=tree)
    write_text(D + "webresh_adapter_stderr.log", r.stderr)
    r.check_returncode()
    return [json.loads(line) for line in r.stdout.splitlines() if line.startswith("{")]


def normalize(rows):
    for r in rows:
        if not r.get("rise") or not r.get("tithi"):
            continue
        o = {"jd0": r["jd0"], "sunrise": r["rise"], "tithi_index": r["tithi"][0][0] - 1}
        if r.get("masa"):
            o["month"] = r["masa"][0] - 1
        for k in ("tithi", "nakshatra", "yoga"):
            if r.get(k) and r[k][0][1] is not None:
                o[k] = r[k][0][1]
        yield o


def blind(lib, obs_files):
    rows, events = [], []
    for i, f in enumerate(obs_files):
        raw = json.loads(f.read_text(encoding="utf-8"))
        day_rows = list(normalize(raw))
        rng = np.random.default_rng(SEED)
        perm = rng.permutation(len(day_rows))
        state = np.ones(SHAPE, bool)
        for n, p in enumerate(perm[:30], 1):
            o = day_rows[p]
            mask = consistency(lib, o)
            state &= mask
            events.append({"observable_id": i, "n": n, "jd0": o["jd0"], "single_day_survivors": int(mask.sum()),
                           "intersection_size": int(state.sum()), "any_candidate_for_day": bool(mask.any())})
            if n in (1, 3, 10, 30):
                a = attribute(state, FACTORS, REFERENCE)
                rows.append({"observable_id": i, "days_used": n, "state": a.status, "remaining": a.n_consistent,
                             "reported": a.identified, "undetermined": a.undetermined})
        if not day_rows:
            rows.append({"observable_id": i, "days_used": 0, "state": "no usable application observations", "remaining": None, "reported": {}})
    return rows, events


def main():
    lock = EXT / "node_env/node_modules/.package-lock.json"
    with experiment("A86-external", "8.6", "What does the frozen attributor infer from the two original applications?",
                    inputs=[str(lock.relative_to(ROOT)), "scripts/final_validation/upstream_runner.py", "scripts/final_validation/upstream_runner.mjs",
                            "data/ephemerides/de440s.bsp"], seed=SEED,
                    frozen={"commit_shas": REVS, "start": FIRST, "civil_dates_per_variant": DAYS, "prefixes": [1, 3, 10, 30],
                            "matching": "original estimator, unrounded observable timestamps", "candidate_space": 1920},
                    tolerances={"event_s": TAU_EVENT_S, "sunrise_s": TAU_SUN_S},
                    limitations=["Horizon semantics are independently documented but realized differently by the older Swiss and Astronomy Engine programs."]):
        specs = [(NODE_REPO, "purnimanta", "lahiri", "application default"),
                 (NODE_REPO, "amanta", "lahiri", "engine default"),
                 (NODE_REPO, "purnimanta", "raman", "documented variant"),
                 (WEB_REPO, "amanta", "lahiri", "built-in conventions")]
        ref, files, manifest = [], [], []
        for i, (repo, month, aya, variant) in enumerate(specs):
            records = acquire(repo, month, aya)
            files.append(write_json(D + f"observable_outputs/group_{i}.json", records))
            ref.append({"observable_id": i, "repo": repo, "version": REVS[repo], "variant": variant,
                        "directly_mapped_factors": {"station": "ujjain", "month naming": month, "critical instant": "sunrise"},
                        "ayanamsa_family": aya, "rise_convention": "Astronomy Engine SearchRiseSet" if repo == NODE_REPO else "Swiss BIT_DISC_CENTER",
                        "unsupported_or_undetermined": ["exact mapping to fixed sunrise altitude", "exact ayanamsa normalization", "exact TT conversion"],
                        "reference_code": "src/lib/panchanga/types.ts and src/lib/astro/sunrise.ts" if repo == NODE_REPO else "panchanga.py: sunrise, nakshatra, yoga, masa"})
            manifest.append({"observable_id": i, "repo": repo, "commit": REVS[repo], "rows": len(records),
                             "rows_with_program_errors": sum("errors" in r for r in records), "output_sha256": sha(files[-1])})
        write_json(D + "program_manifest.json", manifest)
        write_json(D + "source_configuration_reference.json", ref)
        write_text(D + "webresh_api_shim.md", """# Legacy Swiss Ephemeris adapter

Use the repository's existing upstream runner. It converts the old rise_trans latitude and longitude arguments to the geopos tuple, preserving the caller's event flags. It unwraps the modern calc_ut pair to the older positional array. The application source and its calendar and astronomical expressions are executed as provided by the pinned commit.""")
        rows, events = blind(CachedLibrary(), files)
        write_csv(D + "blind_attribution_results.csv", rows)
        comps = []
        for r in rows:
            truth = ref[r["observable_id"]]["directly_mapped_factors"]
            for f, value in r["reported"].items():
                comps.append({"observable_id": r["observable_id"], "days_used": r["days_used"], "factor": f, "reported": value,
                              "source_reference": truth.get(f), "agrees": value == truth[f] if f in truth else None})
        write_csv(D + "factor_validation.csv", comps)
        write_csv(D + "unexplained_discrepancies.csv", [r for r in events if not r["any_candidate_for_day"]])
        write_json(D + "summary.json", {"groups": len(files), "30_day_results": [r for r in rows if r["days_used"] == 30],
                   "independence": "The attributor read only normalized application observations before factor reports were joined with source metadata."})


if __name__ == "__main__":
    main()
