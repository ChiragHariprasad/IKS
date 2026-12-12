"""Task 1.5, second cohort: the surendrajat/panchang fixes named by the rule in the freeze manifest, run on the original program."""
from __future__ import annotations

import subprocess

import numpy as np
from common import ROOT, experiment, read_json, sha, write_csv, write_json
from defects import S, node_rows
from upstream import EXT, External, differ, property_flags, structural_flags

D = "verification/prospective/"
COHORT = ("40d9b1f", "0b669ac", "183c036")  # every fix(engine|ephemeris|astro|panchanga) commit except the two in the corpus
# The three default settings were fixed before any of these diffs was read. The last was chosen from the commit, so it is a targeted case.
DEFAULT = {"ujjain": (23.1765, 75.7885, "2024-03-21", 365, "Asia/Kolkata", 5.5, "amanta", "lahiri"), "ujjain_purnimanta": (23.1765, 75.7885, "2024-03-21", 365, "Asia/Kolkata", 5.5, "purnimanta", "lahiri"),
           "trondheim": (63.43, 10.39, "2024-03-21", 365, "Europe/Oslo", 1.0, "amanta", "lahiri")}
TARGET = {"40d9b1f": ("Mesha ingress month", (23.1765, 75.7885, "2024-04-01", 30, "Asia/Kolkata", 5.5, "amanta", "lahiri")),
          "0b669ac": ("DST starts at midnight (Havana, 10 March 2024)", (23.11, -82.37, "2024-03-01", 20, "America/Havana", -5.0, "amanta", "lahiri")),
          "183c036": ("Raman ayanamsa", (23.1765, 75.7885, "2024-03-21", 365, "Asia/Kolkata", 5.5, "amanta", "raman"))}


def both(rev, c):
    lat, lon, first, n, tz, off, month, aya = c
    return [External([{"elapsed_year": None, **r} for r in node_rows(v, lat, lon, first, n, tz, month, aya)], off, purnimanta=month == "purnimanta") for v in (f"{rev}~1", rev)]


def main() -> None:
    fr = read_json(D + "freeze_manifest.json")
    frozen = {f: h for f, h in fr["files"].items() if f != "scripts/final_validation/upstream_runner.py"}
    changed = [f for f, h in frozen.items() if sha(ROOT / f) != h]
    if changed:
        raise SystemExit(f"frozen files changed: {changed}")
    rows, errors = [], []
    with experiment("V15-second-cohort", "1.5", "Does the frozen verifier detect the unseen engine fixes of the third program?", frozen=frozen,
                    limitations=["Three commits.", "Only the property and structural layers apply: no frozen differential bound exists for this program.", "The targeted settings were chosen from the commits and are not prospective populations."]):
        for rev in COHORT:
            subject = subprocess.run(["git", "-C", str(EXT / S.replace("/", "_")), "log", "-1", "--format=%s", rev], capture_output=True, text=True, encoding="utf-8").stdout.strip()
            for name, c, kind in [(k, v, "default") for k, v in DEFAULT.items()] + [(*TARGET[rev], "targeted")]:
                try:
                    pre, post = both(rev, c)
                except Exception as e:
                    errors.append({"commit": rev, "setting": name, "error": str(e)[-300:]})
                    continue
                flags = [{"property": property_flags(a), "structural": np.any(list(structural_flags(a).values()), axis=0)} for a in (pre, post)]
                new = {k: flags[0][k] & ~flags[1][k] for k in flags[0]}
                # The program prints one ending per limb, so the rule "index step = number of endings" cannot apply to it. It was frozen, so its flags are reported and then set apart.
                applicable = [np.any([v for k, v in structural_flags(a).items() if not k.endswith("_step_equals_endings")], axis=0) for a in (pre, post)]
                new["structural_applicable_rules"] = applicable[0] & ~applicable[1]
                solar = sum(x.get("solar") != y.get("solar") for x, y in zip(pre.rows, post.rows))
                rows.append({"commit": rev, "subject": subject, "setting": name, "kind": kind, "days": len(pre.rows), "days_with_different_limbs": int(differ(pre, post, 1.0, 1.0).sum()), "days_with_different_solar_sign": solar,
                             "crashed_days_before": sum("errors" in r for r in pre.rows), "crashed_days_after": sum("errors" in r for r in post.rows), **{f"detected_days_{k}": int(v.sum()) for k, v in new.items()}})
                print({k: rows[-1][k] for k in ("commit", "setting", "days_with_different_limbs", "days_with_different_solar_sign", "crashed_days_before", "crashed_days_after", "detected_days_property", "detected_days_structural", "detected_days_structural_applicable_rules")}, flush=True)
        write_csv(D + "second_cohort_results.csv", rows)
        write_json(D + "second_cohort_summary.json", {"commits": len(COHORT), "errors": errors,
                   **{kind: {"triggered": sorted({r["commit"] for r in rows if r["kind"] == kind and (r["days_with_different_limbs"] or r["crashed_days_before"])}), "flagged": sorted({r["commit"] for r in rows if r["kind"] == kind and (r["detected_days_property"] or r["detected_days_structural"])}),
                          "genuinely_detected": sorted({r["commit"] for r in rows if r["kind"] == kind and (r["detected_days_property"] or r["detected_days_structural_applicable_rules"])})} for kind in ("default", "targeted")}})


if __name__ == "__main__":
    main()
