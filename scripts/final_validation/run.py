"""Reproduction entry point for the delivered final-validation experiments."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time

from common import CACHE, OUT, ROOT
from replays import REPLAYS

VERIFY = ROOT / "scripts/final_validation"

RUNS = {
    "1.1": ("verification.py", "1.1"),
    "1.2": ("verification.py", "1.2"),
    "1.3": ("defects.py",),
    "1.4": ("verification.py", "1.4"),
    "1.5": ("prospective.py",),
    "2.3B": ("mutation.py", "development"),
    "2.3C": ("mutation.py", "fresh-uncertainty"),
    "3.1": ("classical.py",),
    "3.2": ("classical.py",),
    "3.3": ("classical.py",),
    "3.4": ("calendrica.py",),
    "3.5": ("classical.py",),
    "3.6": ("profile_audit.py",),
    "4.1": ("residuals.py",),
    "4.2": ("clock_models.py",),
    "4.3": ("interpolation.py",),
    "4.4": ("interpolation.py",),
    "4.5": ("anchor.py",),
    "4.6": ("interpolation.py",),
    "4.7": ("anchor.py",),
    "5.1": ("inference.py",),
    "5.2": ("inference.py",),
    "5.3": ("inference.py",),
    "6.1": ("ingresses.py",),
    "6.2": ("months.py",),
    "6.3": ("months.py",),
    "7.1": ("alignment.py",),
    "8.1": ("attribution_audit.py",),
    "8.2": ("attribution_audit.py",),
    "8.3": ("hidden_program.py",),
    "8.4": ("hidden_program.py",),
    "8.5": ("near_miss.py",),
    "8.6": ("external_attribution.py",),
    "8.7": ("outliers.py",),
    "8.8": ("attribution_audit.py",),
    "8.9": ("scalability.py",),
    "9.1": ("label_flip.py",),
    "9.2": ("physical_budget.py",),
    "longitude": ("longitude_dependence.py",),
    "unify": ("unify_residuals.py",),
    "exceptional-months": ("exceptional_months.py",),
    "platforms": ("platform_replay.py",),
    "mutation-exact": ("historical_uncertainty_mutants.py",),
}
PHASES = {
    "0": ["baseline"],
    "1": ["1.1", "1.2", "1.3", "1.4", "1.5"],
    "2": ["2.3B", "2.3C"],
    "3": ["3.1", "3.6", "replay:arya", "replay:classical", "replay:pancanga", "3.4"],
    "4": ["6.1", "4.1", "4.3", "4.5", "4.2", "replay:mechanisms", "replay:city"],
    "5": ["5.1", "4.2", "longitude"],
    "6": ["6.1", "6.2", "exceptional-months"],
    "7": ["7.1"],
    "8": ["8.1", "replay:blackbox", "8.3", "8.5", "8.6", "8.7", "8.9"],
    "9": ["9.1", "test", "replay:budget", "9.2", "replay:horizons", "replay:heldout"],
    "10": ["summarize", "verify"],
}
MANIFESTS = {
    "1.1": ("V11-negative-epoch",), "1.2": ("V12-property",), "1.3": ("V13-defect-corpus",), "1.4": ("V14-layers",),
    "1.5": ("V15-prospective",), "2.3B": ("M2B-development",), "2.3C": ("M2C-fresh_uncertainty",),
    "3.1": ("C31-mean-elements", "C32-corrections", "C33-vakyas"), "3.6": ("C36-profile-audit",), "4.1": ("M41-residuals",),
    "4.2": ("M42-clock-models",), "4.3": ("M43-nirlon-interpolation", "M44-event-grid"),
    "4.4": ("M44-event-grid",), "4.5": ("M47-anchor-split", "M45-yoga-anchor"), "4.7": ("M47-anchor-split",),
    "3.4": ("C34-calendrica-original",), "longitude": ("S52-longitude-blocks",), "unify": ("M41-unified-residuals",),
    "exceptional-months": ("M62-kshaya-1963-1983",),
    "5.1": ("S51-52-inference",), "6.1": ("M61-solar-ingress",), "6.2": ("M62-63-month-trace",),
    "7.1": ("A71-alignment",), "8.1": ("A81-grid", "A82-proposition", "A88-config-intervals"),
    "8.3": ("A83-84-hidden-fresh",), "8.4": ("A83-84-hidden-fresh",), "8.5": ("A85-near-miss",),
    "8.6": ("A86-external",), "8.7": ("A87-outliers",), "8.9": ("A89-scalability",),
    "9.1": ("U91-label-risk",), "9.2": ("U92-physical-budget",),
    "platforms": ("R93-platforms",), "mutation-exact": ("M2B-exact-historical-sites",),
}


def python(args, **kwargs):
    cwd = kwargs.pop("cwd", ROOT)
    return subprocess.run([sys.executable, "-X", "utf8", *map(str, args)], cwd=cwd, check=True, **kwargs)


def execute(target, resume):
    if target.startswith("phase:"):
        for step in PHASES[target.removeprefix("phase:")]:
            execute(step, resume)
    elif target.startswith("replay:"):
        name = target.removeprefix("replay:")
        if name not in REPLAYS:
            raise SystemExit(f"Unknown replay {name}")
        python([VERIFY / "replays.py", name, *(["--resume"] if resume else [])])
    elif target in RUNS:
        from common import read_json
        manifest_names = MANIFESTS.get(target, ())
        if resume and manifest_names and all((OUT / f"manifests/{m}.json").exists() and read_json(f"manifests/{m}.json")["exit_status"] == "ok"
                                             for m in manifest_names):
            print(f"{target} retained from existing evidence")
            return
        if target == "2.3C" and not (OUT / "mutation/freeze_manifest.json").is_file():
            python([VERIFY / "mutation.py", "freeze"])
        script, *args = RUNS[target]
        python([VERIFY / script, *args])
    elif target in {"baseline", "test"}:
        first = target == "baseline"
        if first and not (OUT / "baseline/environment.json").is_file():
            python([VERIFY / "baseline.py"])
        destination = CACHE / "test_replays"
        destination.mkdir(parents=True, exist_ok=True)
        import tempfile
        from pathlib import Path
        attempt = Path(tempfile.mkdtemp(prefix=target + "-", dir=destination))
        sandbox = attempt / "checkout"
        for d in ("data", "docs", "experiments", "manuscript", "research", "results", "scripts", "src", "tests", "worker"):
            if d == "manuscript" and not (ROOT / d).is_dir():
                continue
            shutil.copytree(ROOT / d, sandbox / d, ignore=shutil.ignore_patterns("__pycache__"))
        for f in ("pyproject.toml", "README.md", "uv.lock", "CITATION.cff", ".gitignore", "Dockerfile", "compose.yaml"):
            shutil.copy2(ROOT / f, sandbox / f)
        if (ROOT / ".github").is_dir():
            shutil.copytree(ROOT / ".github", sandbox / ".github")
        command = [sys.executable, "-X", "utf8", "-m", "pytest", "-o", "addopts=", "-ra", f"--junitxml={attempt / 'junit.xml'}"]
        start = time.perf_counter()
        with (attempt / "stdout.log").open("wb") as stdout, (attempt / "stderr.log").open("wb") as stderr:
            result = subprocess.run(command, cwd=sandbox, env=os.environ | {"PYTHONPATH": str(sandbox / "src")},
                                    stdout=stdout, stderr=stderr)
        (attempt / "execution.json").write_text(json.dumps({"command": command, "cwd": str(sandbox),
            "runtime_s": time.perf_counter() - start, "exit_code": result.returncode}, indent=2) + "\n", encoding="utf-8")
        print(f"Current working-tree test replay saved at {attempt}")
        result.check_returncode()
    elif target == "summarize":
        from summarize import main
        main()
    elif target == "verify":
        from summarize import verify
        verify()
    elif target == "plots":
        from plots import main
        main()
    else:
        raise SystemExit(f"Unknown experiment {target}. See reports/final_validation/REPRODUCE.md.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target")
    parser.add_argument("--resume", action="store_true", help="Reuse existing successful experiment artifacts")
    args = parser.parse_args()
    execute(args.target, args.resume)
