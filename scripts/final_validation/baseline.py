"""Phase 0: record the repository before anything is changed. Refuses to overwrite an existing baseline."""
import platform
import shutil
import subprocess

from common import OUT, ROOT, deps, git, sha, write_csv, write_json, write_text

if (OUT / "baseline/environment.json").exists():
    raise SystemExit("baseline already captured; it is never overwritten")

ps = lambda c: subprocess.run(["powershell", "-NoProfile", "-Command", c], capture_output=True, text=True).stdout.strip()
lock = {}
for line in (ROOT / "research/heldout_saka1946_protocol.md").read_text(encoding="utf-8").splitlines():
    if " *" in line and len(line.split(" *")[0]) == 64:
        h, f = line.split(" *")
        now = sha(ROOT / f) if (ROOT / f).exists() else None
        lock[f] = {"recorded": h, "now": now, "same": h == now}
write_json("baseline/environment.json", {
    "branch": git("branch", "--show-current").strip(), "commit": git("rev-parse", "HEAD").strip(), "os": platform.platform(), "machine": platform.machine(),
    "cpu": ps("(Get-CimInstance Win32_Processor).Name"), "logical_processors": ps("(Get-CimInstance Win32_ComputerSystem).NumberOfLogicalProcessors"),
    "memory_bytes": ps("(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"), "dependencies": deps(), "uv_lock_sha256": sha(ROOT / "uv.lock"),
    "ephemerides": {f.name: sha(f) for f in (ROOT / "data/ephemerides").iterdir()}, "eop": {f.name: sha(f) for f in (ROOT / "data/eop").iterdir()},
    "datasets": {f.relative_to(ROOT).as_posix(): sha(f) for d in ("golden_vectors", "external_manifests", "benchmark") for f in sorted((ROOT / "data" / d).rglob("*")) if f.is_file()},
    "profiles": {f.name: sha(f) for f in sorted((ROOT / "data/profiles").iterdir())},
    "experiment_scripts": {f.name: sha(f) for f in sorted((ROOT / "scripts").glob("*.p*"))},
    "external_reference_implementations": ["Astronomy Engine (dependency)", "Swiss Ephemeris via pyswisseph (uv run --with)", "Pancanga 3.14 (tmp/pancanga_src)", "JPL Horizons vectors (data/golden_vectors)"],
    "attribution_candidate_space": {"defined_in": "scripts/run_blackbox_attribution.py", "configurations": 1920}, "freeze_protocol_hashes": lock})
write_text("baseline/repository_state.txt", "\n\n".join(f"$ git {' '.join(a)}\n{git(*a)}" for a in (("branch", "-vv"), ("log", "-5", "--oneline"), ("status", "--porcelain=v1", "-uall"), ("diff", "HEAD", "--stat"))))
(OUT / "baseline/uncommitted_changes.patch").write_text(git("diff", "HEAD", "--", "src", "scripts", "tests", "data", "docs", "research", "README.md", ".gitignore"), encoding="utf-8", newline="\n")
rows = []
for base in ("results", "manuscript", "docs", "research", "src", "scripts", "tests", "data", "experiments"):
    for f in sorted((ROOT / base).rglob("*")):
        if f.is_file() and "__pycache__" not in f.parts and "final_validation" not in f.parts:
            rows.append({"path": f.relative_to(ROOT).as_posix(), "bytes": f.stat().st_size, "sha256": sha(f)})
write_csv("baseline/artifact_inventory.csv", rows)
for d in ("results/processed", "results/tables", "manuscript/generated"):
    shutil.copytree(ROOT / d, OUT / "baseline/frozen_results" / d)
for f in ("manuscript/main.tex", "docs/claims_ledger.csv"):
    (OUT / "baseline/frozen_results" / f).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / f, OUT / "baseline/frozen_results" / f)
print(len(rows), "files;", {k: v["same"] for k, v in lock.items()})
