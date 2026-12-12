"""Compare current Windows and Fedora WSL daily records with matched libraries."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from calendrica import linux_path
from common import ROOT, experiment, write_json, write_text
from compare_platform_records import walk

D = "reproducibility/platforms/"
PAIRS = (("siddhanta_exact", "saura_paksa_burgess_v1"), ("skyfield_de440s", "imd_pac_variable_ayanamsa_de440_v1"),
         ("astronomy_engine_vsop", "imd_pac_variable_ayanamsa_de440_v1"))
PACKAGES = ("numpy", "scipy", "skyfield", "jplephem", "astronomy-engine", "astropy", "astropy-iers-data", "pyerfa", "pydantic", "pyyaml", "psutil")
ENV_CODE = ("import json, sys, platform; from importlib.metadata import version;"
            f" print(json.dumps(dict(python=sys.version, platform=platform.platform(), versions={{p:version(p) for p in {PACKAGES!r}}})))")


def main():
    distro = os.environ.get("FV_WSL_DISTRO", "FedoraLinux-42")
    interpreter = os.environ.get("FV_LINUX_PYTHON", "/home/chirag/.cache/bp_linux_venv/bin/python")
    linroot = linux_path(ROOT)
    bases = {"windows": [sys.executable, "-X", "utf8"], "fedora_wsl": ["wsl", "-d", distro, "--", "env",
             f"PYTHONPATH={linroot}/src", "PYTHONDONTWRITEBYTECODE=1", interpreter, "-X", "utf8"]}
    inputs = ["uv.lock", "data/ephemerides/de440s.bsp", "data/eop/dut1_window.json",
              *sorted({f"data/profiles/{p}.yaml" for _, p in PAIRS})]
    with experiment("R93-platforms", "9.3", "Do daily calendar records agree between Windows and Fedora WSL under matched scientific package versions?",
                    inputs=inputs, frozen={"engine_profile_pairs": PAIRS, "days": 120, "packages_to_match": PACKAGES,
                                          "workload": "existing repro_runner with records enabled"},
                    limitations=["One physical host with separate Windows and Fedora WSL runtime environments; interpreter minor versions may differ."]) as m:
        envs = {}
        for name, cmd in bases.items():
            result = subprocess.run([*cmd, "-c", ENV_CODE], capture_output=True, encoding="utf-8", check=True, cwd=ROOT)
            envs[name] = json.loads(result.stdout)
        match = envs["windows"]["versions"] == envs["fedora_wsl"]["versions"]
        write_json(D + "environments.json", {"versions_match": match, **envs})
        if not match:
            raise RuntimeError("Validation library versions differ")

        def run(job):
            plat, engine, profile = job
            root = str(ROOT) if plat == "windows" else linroot
            cmd = [*bases[plat], "-m", "beyond_panchanga.benchmark.repro_runner", root, engine, profile, "120", "--include-records"]
            result = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace", cwd=ROOT)
            stem = f"{D}{plat}/{engine}"
            write_text(stem + ".stderr.log", result.stderr)
            result.check_returncode()
            value = json.loads(result.stdout)
            value["execution_command"] = cmd
            write_json(stem + ".json", value)
            return (plat, engine), value

        with ThreadPoolExecutor(3) as pool:
            executed = dict(pool.map(run, [(plat, eng, prof) for plat in bases for eng, prof in PAIRS]))
        rows = []
        for eng, prof in PAIRS:
            a, b = (executed[plat, eng] for plat in bases)
            diff, count = defaultdict(list), defaultdict(int)
            walk(a["records"], b["records"], "", diff, count)
            rows.append({"engine": eng, "profile": prof, "days": a["days_evaluated"], "discrete": dict(count),
                         "maximum_absolute_numeric_differences": {k: max(v) for k, v in diff.items()},
                         "strict_digest_same": a["strict_sha256"] == b["strict_sha256"],
                         "quantized_digest_same": a["quantized_sha256"] == b["quantized_sha256"]})
        write_json(D + "comparison.json", {"engines": rows, "scientific_versions_match": match, "physical_hosts": 1})


if __name__ == "__main__":
    main()
