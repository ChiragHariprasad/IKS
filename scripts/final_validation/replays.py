"""Run existing research scripts without writing to the manuscript evidence tree."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

from common import CACHE, OUT, ROOT, experiment, sha, write_json


REPLAYS = {
    "classical": ("3.1,3.4,6.2,6.3,9.3", "validate_classical_engine", "e1_classical_validation"),
    "arya": ("3.2,3.3,3.5,9.3", "validate_arya_external", "e1_arya_external"),
    "pancanga": ("3.4,6.2,9.3", "compare_pancanga", "e1_pancanga"),
    "heldout": ("4.1,4.2,4.6,5.1,5.2,5.3,9.3", "evaluate_saka1946_heldout", "e1_saka1946_heldout"),
    "mechanisms": ("4.2,4.5,4.6,4.7,5.1,5.3,9.3", "analyze_residual_mechanisms", "e1_residual_mechanisms"),
    "city": ("4.4,9.3", "reproduce_city_tables", "e1_city_tables"),
    "horizons": ("9.3", "compare_horizons_frames", "e2_horizons_frames"),
    "dependence": ("5.2,9.3", "analyze_e1_dependence", "e1_block_bootstrap_sensitivity"),
    "budget": ("9.1,9.2,9.3", "analyze_uncertainty_budget", "e5_uncertainty_budget"),
    "blackbox": ("8.1,8.3,8.5,9.3", "run_blackbox_attribution", "e4_blackbox_attribution"),
}

EXTRA_INPUTS = {
    "pancanga": ("tmp/pancanga_src/pancanga3.14.pl",),
    "dependence": ("results/raw/EXP-E1-SOURCE-CONFORMANCE/events.parquet",),
    "budget": ("results/processed/e1_residual_mechanisms.json",),
}


def replay(name: str, resume: bool = False) -> str:
    tasks, script, target = REPLAYS[name]
    relative = f"results/processed/{target}.json"
    destination = OUT / "reproducibility" / "replays" / name
    if resume and destination.exists():
        for old in sorted(destination.glob("attempt-*"), reverse=True):
            comparison = old / "comparison.json"
            manifest = OUT / "manifests" / f"R-{name}-{int(old.name.rsplit('-', 1)[1]):02d}.json"
            if comparison.exists() and manifest.exists() and json.loads(manifest.read_text(encoding="utf-8"))["exit_status"] == "ok":
                return str(comparison.relative_to(OUT))
    number = 1
    while (attempt := destination / f"attempt-{number:02d}").exists():
        number += 1
    attempt.mkdir(parents=True)
    sandbox = CACHE / "replays" / name / attempt.name
    local_files = tuple(f.relative_to(ROOT).as_posix() for f in sorted((ROOT / "data").rglob("*")) if f.is_file())
    inputs = (*local_files, *EXTRA_INPUTS.get(name, ()))
    experiment_id = f"R-{name}-{number:02d}"
    with experiment(
        experiment_id, tasks, f"Does {script} reproduce its preserved numerical output?",
        inputs=inputs, roles={"data": "existing benchmark and model inputs", relative: "comparison artifact"},
        frozen={"script": f"scripts/{script}.py", "script_sha256": sha(ROOT / f"scripts/{script}.py"),
                "comparison": "parsed JSON equality; preserve both sides", "legacy_parameters": "unchanged defaults"},
        limitations=["Replay of an existing experiment and dataset. Task IDs indicate relevance, not completion."],
    ) as manifest:
        for directory in ("data", "scripts", "src"):
            shutil.copytree(ROOT / directory, sandbox / directory, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("__pycache__", "final_validation"))
        for item in EXTRA_INPUTS.get(name, ()):
            copy = sandbox / item
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / item, copy)
        (sandbox / relative).parent.mkdir(parents=True, exist_ok=True)
        pythonpath = os.pathsep.join(p for p in (str(sandbox / "src"), os.environ.get("FV_EXTRA_PYTHONPATH")) if p)
        env = os.environ | {"PYTHONPATH": pythonpath, "PYTHONIOENCODING": "utf-8", "MPLBACKEND": "Agg"}
        arguments = list(EXTRA_INPUTS[name]) if name == "pancanga" else []
        command = [sys.executable, "-X", "utf8", f"scripts/{script}.py", *arguments]
        manifest.update(command=command, working_directory=str(sandbox))
        with (attempt / "stdout.log").open("wb") as stdout, (attempt / "stderr.log").open("wb") as stderr:
            process = subprocess.run(command, cwd=sandbox, env=env, stdout=stdout, stderr=stderr)
        manifest["process_exit_code"] = process.returncode
        raw = sandbox / relative
        if raw.is_file():
            shutil.copy2(raw, attempt / raw.name)
        if process.returncode:
            raise RuntimeError(f"{script} exited {process.returncode}. See {attempt / 'stderr.log'}")
        baseline = OUT / "baseline/frozen_results" / relative
        prior = json.loads(baseline.read_text(encoding="utf-8"))
        current = json.loads(raw.read_text(encoding="utf-8"))
        return write_json((attempt / "comparison.json").relative_to(OUT).as_posix(), {
            "experiment_id": experiment_id, "original": str(baseline.relative_to(OUT)),
            "reproduced": str((attempt / raw.name).relative_to(OUT)), "equal": prior == current,
            "original_sha256": sha(baseline), "reproduced_sha256": sha(raw),
            "different_top_level_keys": sorted(k for k in prior.keys() | current.keys() if prior.get(k) != current.get(k)),
        }).relative_to(OUT).as_posix()


if __name__ == "__main__":
    print(replay(sys.argv[1], "--resume" in sys.argv[2:]))
