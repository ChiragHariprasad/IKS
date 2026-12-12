"""Final additive layer: statuses, numbers and checksums of the work finished after the closure freeze. Writes only new files."""
from __future__ import annotations

import csv
import hashlib
from collections import Counter

import pandas as pd
from common import OUT, ROOT, git, read_json, write_csv, write_text

# task: (final status, what the supplement adds, evidence, what is still open)
UPDATE = {
    "0.2": ("Completed", "The capture command is recorded in SUPPLEMENT_REPORT.md.", "baseline/test_execution.log", "Standard error was not stored separately."),
    "1.3": ("Completed", "All 13 original programs or their parents ran against the transcriptions.", "verification/defect_corpus/transcription_fidelity.json", "Two declared faults were never implemented in the corpus. The original Nakshatra code does not run under Python 3."),
    "1.5": ("Partial", "A second cohort of three unseen commits ran. One of two triggered faults was genuinely detected.", "verification/prospective/second_cohort_summary.json", "Recall on ordinary daily output stays undefined: 0 of 33 commits changed the default daily output."),
    "2.2": ("Partial", "36 physical references and 15 closed-form tests pass.", "mutation/uncertainty_reference_tests.csv", "The production code has no correlated-input propagation."),
    "2.3": ("Partial", "289 mutants of seven unseen modules ran. Survivors are classified.", "mutation/summary.json", "Survivors on executed lines were not each proven non-equivalent."),
    "3.1": ("Completed", "Digit loss, other integer constants and civil-day counts were tested.", "classical/imd_mean_elements/extended_summary.json", "The +8.61 arcsec Moon residual is unexplained."),
    "3.2": ("Partial", "Twelve workings were compared. A linear correction gives all 12 printed integers.", "classical/khandakhadyaka/working_variants.csv", "No source page was available to show which working was used."),
    "4.6": ("Partial", "Constant, time-shift and speed models with 14, 28 and 56-day blocks, with and without the anchor, and held-out blocks.", "modern/nirlon/lunar_residual_models.csv", "A monthly structure remains after the speed term. No lunar-phase term and no second profile were fitted."),
    "5.2": ("Completed", "The null was calibrated by blocks and its false-alarm rate measured.", "statistics/dependence/likelihood_ratio_size.json", "The noise laws in the size check are assumed, so the p-values are exploratory."),
    "5.3": ("Completed", "One row per ending outside the printed minute, with three adjustments.", "modern/residuals/endings_outside_rounding.csv", "Endings that stay outside are listed as unexplained."),
    "8.1": ("Completed", "The spline library was compared with the production engine and every true prediction with its bound.", "attribution/hidden_program/legacy_replay_summary.json", ""),
    "8.2": ("Completed", "12,000 prefixes were checked for monotonicity and 9,000 labels for equality.", "attribution/prefix_monotonicity.csv", ""),
    "8.3": ("Completed", "The original 300 configurations were rerun with one row each.", "attribution/hidden_program/table_xiv_compatible.csv", ""),
    "8.5": ("Completed", "Closure run: 100 configurations at all four prefixes.", "attribution/closure/near_miss_summary.json", ""),
    "8.7": ("Completed", "Observation-level and day-level robustness with foreign acceptance.", "attribution/outliers/foreign_acceptance_tradeoff.csv", ""),
    "8.8": ("Completed", "Cluster bootstrap over the original 300 configurations.", "attribution/hidden_program/table_xiv_compatible.csv", ""),
    "9.3": ("Completed", "86 of 86 tests pass in a snapshot. Ten headline numbers were recomputed.", "reproducibility/spot_checks.csv", ""),
}


def main() -> None:
    with (OUT / "EXECUTION_STATUS.csv").open(encoding="utf-8", newline="") as f:
        tasks = list(csv.DictReader(f))
    rows = []
    for t in tasks:
        state, added, evidence, open_ = UPDATE.get(t["task_id"], (t["status"], "", t["evidence"], t["unresolved_or_blocker"]))
        if not (OUT / evidence).exists():
            raise SystemExit(f"{t['task_id']}: {evidence} is missing")
        rows.append({"Task ID": t["task_id"], "Description": t["description"], "Status": state, "Status before the supplement": t["status"], "Code changed": t["code_changed"], "Experiment executed": t["experiment_executed"], "Evidence path": evidence, "Added": added, "Blocker or open point": open_})
    write_csv("SUPPLEMENT_STATUS.csv", rows)
    count = Counter(r["Status"] for r in rows)

    lrt = {(r["years"], r["block_days"]): r for r in read_json("statistics/dependence/likelihood_ratio_results.json")}
    size = read_json("statistics/dependence/likelihood_ratio_size.json")
    null, alt = [r for r in size if r["offsets"].startswith("null")], [r for r in size if not r["offsets"].startswith("null")]
    tails = read_json("modern/residuals/endings_outside_rounding_summary.json")["counts"]
    legacy = read_json("attribution/hidden_program/legacy_replay_summary.json")
    mut = read_json("mutation/summary.json")
    fits = pd.read_csv(OUT / "modern/nirlon/lunar_residual_models.csv")
    held = pd.read_csv(OUT / "modern/nirlon/lunar_model_heldout_blocks.csv")
    nir = fits[(fits.data.str.startswith("Nirlon")) & (fits["sample"] == "all") & (fits.model == "bias and speed")]
    before, after = nir[nir.anchor == "before anchor"].iloc[0], nir[nir.anchor == "after anchor"].iloc[0]
    hb = held[(held.data.str.startswith("Nirlon")) & (held["sample"] == "all") & (held.anchor == "before anchor")].set_index("model").heldout_rms_arcsec
    xiv = pd.read_csv(OUT / "attribution/hidden_program/table_xiv_compatible.csv").set_index(["cohort", "days"])
    trade = pd.read_csv(OUT / "attribution/outliers/foreign_acceptance_tradeoff.csv").set_index(["days", "level", "allowed"])
    lr_rows = "\n".join(f"| {y} | {lrt[y, 28]['lr']:.2f} | {lrt[y, 28]['p_chi2_independent']:.3f} | {lrt[y, 28]['p_block_bootstrap']:.3f} | {lrt[y, 28]['p_block_bonferroni_8']:.2f} |" for y in ("1946", "1948", "1946+1948"))
    tail_rows = "\n".join(f"| {y} | " + " | ".join(str(c[k]["outside_30s"]) for k in ("before adjustment", "shared offset", "angular model", "combined")) + f" | {c['before adjustment']['n']} |" for y, c in tails.items())
    xiv_rows = "\n".join(f"| {c} | {d} | {r.factors_reported} | {r.wrong_factors} | {r.fully_identified} | {r.factor_coverage:.4f} {r.factor_coverage_cluster_ci95} |" for (c, d), r in xiv.iterrows())
    trade_rows = "\n".join(f"| {d} | {m} | {trade.loc[(d, 'observation', m), 'foreign_accepted']} | {trade.loc[(d, 'day', m), 'foreign_accepted']} | {trade.loc[(d, 'observation', m), 'retained_one ending 120 s']:.2f} | {trade.loc[(d, 'observation', m), 'retained_three endings 120 s']:.2f} | {trade.loc[(d, 'observation', m), 'inside_mean_reported']:.2f} |" for d in (1, 3, 10, 30) for m in range(4))
    write_text("SUPPLEMENT_REPORT.md", f"""# Supplement to the final validation

This report covers work finished after `FINAL_FREEZE_MANIFEST.json` was written. It adds files and changes no frozen report. Where it disagrees with `TECHNICAL_CLOSURE_REPORT.md`, both positions are stated.

Of {len(rows)} tasks, {', '.join(f'{n} are {s.lower()}' for s, n in sorted(count.items()))}. See `SUPPLEMENT_STATUS.csv`.

## Likelihood-ratio test for element-specific clock offsets (5.2)

| Saka year | LR | chi-square p | 28-day block p | times 8 hypotheses |
|---|---:|---:|---:|---:|
{lr_rows}

The closure report withdrew these p-values because the null shifts residuals that were already rounded. The size check tests that concern directly. It simulates printed minutes at the real event times and runs the whole procedure. Under one shared offset the block test rejects in {min(r['reject_block'] for r in null):.1%} to {max(r['reject_block'] for r in null):.1%} of 200 almanacs at the 5% level, over {len(null)} cells. With offsets of −1.3, −0.4 and −4.1 s it rejects in {min(r['reject_block'] for r in alt):.1%} to {max(r['reject_block'] for r in alt):.1%}.

The noise laws are assumed, so the p-values stay exploratory. After the correction for eight hypotheses no year shows an element-specific offset.

## Lunar residual and speed (4.6)

On the Nirlon data the slope is {before.slope_s:.3f} s, 28-day block interval {before.slope_s_ci95_28d}. The intercept is {before.intercept_arcsec:+.3f}″ before the anchor correction and {after.intercept_arcsec:+.3f}″ after it. The slope does not change.

Held-out RMS is {hb['constant bias']:.4f}″ for a constant, {hb['time shift (proportional to speed)']:.4f}″ for a pure time shift and {hb['bias and speed']:.4f}″ for both terms. A pure time shift is therefore not supported. Residual autocorrelation is still {before.lag1_residual_autocorrelation:.2f} at one day and {before.lag27_residual_autocorrelation:.2f} at 27 days, so a monthly effect remains unexplained. The Saka 1946 longitudes are printed to 1″ and cannot resolve the slope.

## Endings more than 30 s from the printed minute (5.3)

| Saka year | Before | Shared offset | Angular model | Combined | Endings |
|---|---:|---:|---:|---:|---:|
{tail_rows}

The shared offset comes from Saka 1948, so 1948 is a fitted year here. The angular model alone does not reduce the count. One Karana in each year has no unique match and is excluded, which gives 1,857 endings for Saka 1946 where the paper has 1,858.

## Classical tables (3.1, 3.2)

Digit loss in the daily motion, one revolution more or less, and one civil day more or less do not remove the +8.61″ of the mean Moon. It stays unexplained.

The Khandakhadyaka's 60° lunar value is 256′. The profile applies an inverse sine and gives 256.61′, which rounds to 257′. A linear correction with the same epicycles gives 256.37′ and all 12 printed integers. This was found after the mismatch was known and no source page was checked. The profile was not changed.

## Attribution (8.1, 8.2, 8.3, 8.7, 8.8)

| Cohort | Days | Factors reported | Wrong | Complete | Factor coverage, cluster 95% |
|---|---:|---:|---:|---:|---|
{xiv_rows}

All {legacy['compared']} stored statuses and set sizes of the original cohort reproduce. The largest true residual is {max(v['max_s'] for k, v in legacy['true_configuration_margins'].items() if 'sunrise' not in k):.1f} s against the 40 s bound for endings and {legacy['true_configuration_margins']['sunrise_abs_residual_s']['max_s']:.1f} s against 36 s for sunrise. No prefix enlarged a set or withdrew a factor. The spline library and the production engine differ by at most {legacy['library_against_production']['max_tithi_ending_gap_s']:.2f} s in Tithi endings, mostly UT1−UTC.

Allowing m wrong values keeps the true program when at most m values are wrong. The price is foreign programs accepted out of 100:

| Days | m | Foreign accepted, values | Foreign accepted, days | Kept after one wrong ending | Kept after three | Factors reported, clean |
|---:|---:|---:|---:|---:|---:|---:|
{trade_rows}

With corrupted input the strict rule is not safe on short records. It reported a wrong factor in {trade.loc[(1, 'day', 0), 'inside_configurations_with_error']} of 480 corrupted or clean cases after 1 day, {trade.loc[(3, 'day', 0), 'inside_configurations_with_error']} after 3, {trade.loc[(10, 'day', 0), 'inside_configurations_with_error']} after 10 and {trade.loc[(30, 'day', 0), 'inside_configurations_with_error']} after 30. The proposition does not cover such input, because its bound is violated.

## Mutation (2.3)

| Cohort | Killed | Survived | Timeout |
|---|---:|---:|---:|
| B, historical operators on the uncertainty module | {mut['B_development']['strengthened']['killed']} | {mut['B_development']['strengthened']['survived']} | {mut['B_development']['strengthened']['timeout']} |
| C, new operators on the uncertainty module | {mut['C_fresh_uncertainty_new_operators']['killed']} | {mut['C_fresh_uncertainty_new_operators']['survived']} | {mut['C_fresh_uncertainty_new_operators']['timeout']} |
| C, seven modules never mutated before | {mut['C_fresh_unseen_modules']['killed']} | {mut['C_fresh_unseen_modules']['survived']} | {mut['C_fresh_unseen_modules']['timeout']} |

Survivors of cohort C: {', '.join(f'{v} {k}' for k, v in mut['C_survivor_classes'].items())}. None was removed from a score. The unseen-module cohort could not run `tests/integration`, so the scores of the archive and provenance modules are low estimates.

Three survivors sat in `attribute()`. `tests/unit/test_identified_set_status.py` now kills them, 16 of 16. That is a development result.

## Code changes not listed in CODE_CHANGES.md

- **Production defect.** `sunrise_coordinate_gum_sensitivity` in `src/beyond_panchanga/uncertainty/analysis.py` accepted a negative or non-finite half-width and treated an unknown distribution name as Gaussian. It now raises `ValueError`. Test: `test_zero_and_invalid_coordinate_uncertainty`.
- **Findings in the defect corpus, left unchanged.** `scripts/run_fault_study.py` declares `zero_elongation_index` and `leap_second_frozen` but never implements them.
- **Tests.** `tests/unit/test_identified_set_status.py`, two tests.
- **Research scripts.** `statistics_gaps.py`, `lr_size.py`, `mean_moon.py`, `khandakhadyaka_variants.py`, `attribution_gaps.py`, `mutation_tables.py`, `spot_checks.py`, `defects.py`, `prospective_second.py`, `supplement.py`.

## Provenance

Two agents worked in this folder on the same brief. This supplement was written by Claude Code. The frozen closure and most phase scripts were written by OpenAI Codex. `reproducibility/spot_checks.csv` recomputes ten headline numbers from raw files. The commits `51fcbf1` and `f7aa082` were not made by Claude Code.

One frozen checksum no longer matches: `manifests/A83-legacy-per-configuration.json`. That experiment was still running when the freeze was taken.

## Reproduce

```powershell
$env:PYTHONPATH = "src"; uv run --no-sync --with coverage python -m coverage run --branch --source=src/beyond_panchanga -m pytest -v --durations=0  # baseline capture
uv run --no-sync python -X utf8 scripts/final_validation/statistics_gaps.py
uv run --no-sync python -X utf8 scripts/final_validation/lr_size.py
uv run --no-sync python -X utf8 scripts/final_validation/mean_moon.py
uv run --no-sync python -X utf8 scripts/final_validation/khandakhadyaka_variants.py
uv run --no-sync --with pyswisseph python -X utf8 scripts/final_validation/attribution_gaps.py
uv run --no-sync python -X utf8 scripts/final_validation/mutation.py fresh-unseen
uv run --no-sync python -X utf8 scripts/final_validation/mutation_tables.py
uv run --no-sync python -X utf8 scripts/final_validation/spot_checks.py
uv run --no-sync python scripts/final_validation/run.py test
uv run --no-sync python -X utf8 scripts/final_validation/supplement.py
```

`mutation.py fresh-unseen` checks the test hashes in `mutation/freeze_manifest.json`. The added test file is not in that list, so a rerun now also uses it and will kill three more mutants.
""")
    sums = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    files = sorted(p for p in OUT.rglob("*") if p.is_file())
    for name, keep in (("raw", lambda p: p.suffix == ".parquet" or p.suffix == ".npz" or "raw" in p.name), ("plots", lambda p: p.suffix in (".png", ".svg"))):
        write_csv(f"{name}/INDEX.csv", [{"path": p.relative_to(OUT).as_posix(), "bytes": p.stat().st_size, "sha256": sums(p)} for p in files if keep(p) and p.relative_to(OUT).parts[0] not in ("raw", "plots", "independent_review_bundle")])
    write_text("reproducibility/supplement_git_status.txt", git("rev-parse", "HEAD") + "\n" + git("status", "--short", "--untracked-files=all") + "\n" + git("diff", "--stat", "60d666e", "--", "src", "tests", "data", "scripts"))
    frozen = {l.split()[1].removeprefix("*") for l in (OUT / "FINAL_SHA256SUMS").read_text(encoding="utf-8").splitlines() if l.strip()}
    new = [p for p in sorted(OUT.rglob("*")) if p.is_file() and p.relative_to(ROOT).as_posix() not in frozen and p.name not in ("SUPPLEMENT_SHA256SUMS", "FINAL_SHA256SUMS")]
    write_text("SUPPLEMENT_SHA256SUMS", "\n".join(f"{sums(p)}  {p.relative_to(ROOT).as_posix()}" for p in new))
    print(count, len(new), "new files")


if __name__ == "__main__":
    main()
