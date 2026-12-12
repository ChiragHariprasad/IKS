"""Validate equivalent classical angles against the authors' executable Lisp."""
from __future__ import annotations

import csv
import os
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np

from common import CACHE, ROOT, experiment, sha, write_csv, write_json, write_text
from validate_classical_engine import arcsec, dr_longitudes

from beyond_panchanga.astronomy import get_engine
from beyond_panchanga.profiles import ProfileRegistry

SOURCE = ROOT / "tmp/external/reingold_calendar-code2"
D = "classical/dershowitz_reingold/"
SEED = 202612146
PROFILE = "saura_paksa_rsine_v1"


def linux_path(path):
    absolute = path.resolve()
    return f"/mnt/{absolute.drive[0].lower()}/" + Path(*absolute.parts[1:]).as_posix()


def main():
    adapter = Path(__file__).with_name("calendrica_adapter.lisp")
    base = CACHE / "sbcl/unpacked"
    lisp = base / "usr/bin/sbcl"
    core = next(base.rglob("sbcl.core"))
    distribution = os.environ.get("FV_WSL_DISTRO", "FedoraLinux-42")
    src = SOURCE / "calendar.l"
    dates = SOURCE / "dates.l"
    seed_file = CACHE / "calendrica_sample_days.txt"
    paths = [lisp, core, adapter, src, dates, SOURCE / "LICENSE"]
    with experiment("C34-calendrica-original", "3.4", "How do the original Common Lisp calendar longitudes compare on aligned elapsed-day inputs?",
                    inputs=[p.relative_to(ROOT).as_posix() for p in paths] + [f"data/profiles/{PROFILE}.yaml"], seed=SEED,
                    frozen={"n_generated_rata_die_dates": 2000, "fixed_day_range": [182257, 766644],
                            "published_vectors": "read the dates constant as given by the authors",
                            "comparison_axis": "nominal elapsed days from each implementation's Kali epoch",
                            "reference": "unchanged published CALENDRICA 4.0"},
                    tolerances={"angle_numerical_arcsec": 1e-5}) as manifest:
        sample = np.random.default_rng(SEED).choice(np.arange(182257, 766645), 2000, replace=False)
        seed_file.write_text("\n".join(str(x) for x in sorted(sample)) + "\n", encoding="ascii")
        cmd = ["wsl", "-d", distribution, "--", linux_path(lisp), "--core", linux_path(core),
               "--script", linux_path(adapter), linux_path(src), linux_path(dates), linux_path(seed_file)]
        manifest["reference_command"] = cmd
        manifest["generated_dates_sha256"] = sha(seed_file)
        run = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace", cwd=ROOT)
        write_text(D + "execution.log", run.stderr + "\n" + run.stdout)
        run.check_returncode()
        refs = list(csv.reader(line for line in run.stdout.splitlines() if line.startswith("FV,")))
        p = ProfileRegistry(ROOT / "data/profiles").get(PROFILE)
        engine = get_engine("siddhanta_exact", ROOT)
        rows, published = [], []
        for _, role, fixed, kali_epoch, sun, moon, tithi, lunar_label, solar_label in refs:
            elapsed = int(fixed) - int(kali_epoch)
            local_jd = p.epoch.julian_date_epoch.value + elapsed
            state = engine.compute_state(p, local_jd)
            diff_s = arcsec(state.sun_sidereal_lon_deg, float(sun))
            diff_m = arcsec(state.moon_sidereal_lon_deg, float(moon))
            same_formula_s, same_formula_m = dr_longitudes(Fraction(elapsed), 488199)
            r = {"sample": role, "fixed_date": int(fixed), "reference_kali_epoch_fixed": int(kali_epoch), "nominal_elapsed_days": elapsed,
                 "matched_engine_jd_ut": local_jd, "reference_fixed_midnight_jd": int(fixed) + 1721424.5,
                 "lisp_sun_deg": float(sun), "lisp_moon_deg": float(moon), "reference_tithi_one_based": int(tithi),
                 "author_traditional_lunar_date": lunar_label, "author_traditional_solar_date": solar_label,
                 "same_formula_sun_arcsec": arcsec(same_formula_s, float(sun)), "same_formula_moon_arcsec": arcsec(same_formula_m, float(moon)),
                 "saura_sun_arcsec": diff_s, "saura_moon_arcsec": diff_m,
                 "saura_tithi_one_based": int(state.elongation_deg // 12) + 1}
            rows.append(r)
            if role == "published inputs":
                published.append(r)
        assert len(rows) == 2000 + len(published) and published
        write_csv(D + "published_vectors.csv", published)
        write_csv(D + "comparison_results.csv", rows)
        write_csv(D + "mismatch_classification.csv", [
            {"quantity": "same formula in local comparison", "classification": "numerical agreement" if max(abs(r[q]) for r in rows for q in
               ["same_formula_sun_arcsec", "same_formula_moon_arcsec"]) < 1e-5 else "numerical discrepancy",
             "mapping": "Compare to the unmodified author's 488199 lunar apsis revolution count."},
            {"quantity": "Saura lunar longitude", "classification": "documented convention difference",
             "mapping": "Saura source has 488203 lunar apsis revolutions; the authors' code uses a bija-corrected 488199."},
            {"quantity": "Calendar dates at sunrise", "classification": "unsupported equivalent mapping",
             "mapping": "Author traditional Hindu sunrise and calendar eras remain in the raw outputs. This comparison aligns only the nominal astronomical elapsed-day coordinate."},
        ])
        commit = subprocess.check_output(["git", "-C", str(SOURCE), "rev-parse", "HEAD"], encoding="utf-8").strip()
        write_json(D + "reference_manifest.json", {"repo": "https://github.com/EdReingold/calendar-code2", "commit": commit,
                   "calendar_l_sha256": sha(src), "dates_l_sha256": sha(dates), "license": "Apache-2.0",
                   "runtime": "SBCL unpacked from Fedora package; WSL", "source_logic_modified": False,
                   "generated_dates": len(sample), "published_date_inputs": len(published),
                   "max_same_formula_sun_arcsec": max(abs(r["same_formula_sun_arcsec"]) for r in rows),
                   "max_same_formula_moon_arcsec": max(abs(r["same_formula_moon_arcsec"]) for r in rows),
                   "max_saura_sun_arcsec": max(abs(r["saura_sun_arcsec"]) for r in rows),
                   "max_saura_moon_arcsec": max(abs(r["saura_moon_arcsec"]) for r in rows)})


if __name__ == "__main__":
    main()
