# Supplement to the final validation

This report covers work finished after `FINAL_FREEZE_MANIFEST.json` was written. It adds files and changes no frozen report. Where it disagrees with `TECHNICAL_CLOSURE_REPORT.md`, both positions are stated.

Of 47 tasks, 36 are completed, 11 are partial. See `SUPPLEMENT_STATUS.csv`.

## Likelihood-ratio test for element-specific clock offsets (5.2)

| Saka year | LR | chi-square p | 28-day block p | times 8 hypotheses |
|---|---:|---:|---:|---:|
| 1946 | 2.49 | 0.289 | 0.354 | 1.00 |
| 1948 | 7.11 | 0.029 | 0.030 | 0.24 |
| 1946+1948 | 10.56 | 0.061 | 0.073 | 0.59 |

The closure report withdrew these p-values because the null shifts residuals that were already rounded. The size check tests that concern directly. It simulates printed minutes at the real event times and runs the whole procedure. Under one shared offset the block test rejects in 5.5% to 7.0% of 200 almanacs at the 5% level, over 6 cells. With offsets of −1.3, −0.4 and −4.1 s it rejects in 94.5% to 100.0%.

The noise laws are assumed, so the p-values stay exploratory. After the correction for eight hypotheses no year shows an element-specific offset.

## Lunar residual and speed (4.6)

On the Nirlon data the slope is -0.286 s, 28-day block interval [-0.31787551277317394, -0.25008512121657905]. The intercept is +0.163″ before the anchor correction and -0.186″ after it. The slope does not change.

Held-out RMS is 0.0212″ for a constant, 0.0214″ for a pure time shift and 0.0171″ for both terms. A pure time shift is therefore not supported. Residual autocorrelation is still 0.81 at one day and 0.76 at 27 days, so a monthly effect remains unexplained. The Saka 1946 longitudes are printed to 1″ and cannot resolve the slope.

## Endings more than 30 s from the printed minute (5.3)

| Saka year | Before | Shared offset | Angular model | Combined | Endings |
|---|---:|---:|---:|---:|---:|
| 1946 | 69 | 48 | 68 | 48 | 1857 |
| 1948 | 95 | 72 | 100 | 66 | 1862 |

The shared offset comes from Saka 1948, so 1948 is a fitted year here. The angular model alone does not reduce the count. One Karana in each year has no unique match and is excluded, which gives 1,857 endings for Saka 1946 where the paper has 1,858.

## Classical tables (3.1, 3.2)

Digit loss in the daily motion, one revolution more or less, and one civil day more or less do not remove the +8.61″ of the mean Moon. It stays unexplained.

The Khandakhadyaka's 60° lunar value is 256′. The profile applies an inverse sine and gives 256.61′, which rounds to 257′. A linear correction with the same epicycles gives 256.37′ and all 12 printed integers. This was found after the mismatch was known and no source page was checked. The profile was not changed.

## Attribution (8.1, 8.2, 8.3, 8.7, 8.8)

| Cohort | Days | Factors reported | Wrong | Complete | Factor coverage, cluster 95% |
|---|---:|---:|---:|---:|---|
| original 300 | 1 | 1130 | 0 | 0 | 0.5381 [0.520952380952381, 0.5547619047619048] |
| original 300 | 3 | 1488 | 0 | 8 | 0.7086 [0.6938095238095238, 0.7233333333333334] |
| original 300 | 10 | 1802 | 0 | 64 | 0.8581 [0.8476190476190476, 0.8685714285714285] |
| original 300 | 30 | 1972 | 0 | 183 | 0.9390 [0.9295238095238095, 0.9480952380952381] |
| fresh 300 | 1 | 1123 | 0 | 1 | 0.5348 [0.518095238095238, 0.550952380952381] |
| fresh 300 | 3 | 1500 | 0 | 14 | 0.7143 [0.6976190476190476, 0.7309642857142857] |
| fresh 300 | 10 | 1774 | 0 | 70 | 0.8448 [0.8319047619047619, 0.8571428571428571] |
| fresh 300 | 30 | 1982 | 0 | 192 | 0.9438 [0.9347619047619048, 0.9523809523809523] |

All 1200 stored statuses and set sizes of the original cohort reproduce. The largest true residual is 34.1 s against the 40 s bound for endings and 34.1 s against 36 s for sunrise. No prefix enlarged a set or withdrew a factor. The spline library and the production engine differ by at most 0.59 s in Tithi endings, mostly UT1−UTC.

Allowing m wrong values keeps the true program when at most m values are wrong. The price is foreign programs accepted out of 100:

| Days | m | Foreign accepted, values | Foreign accepted, days | Kept after one wrong ending | Kept after three | Factors reported, clean |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0 | 9 | 9 | 0.00 | 0.00 | 3.68 |
| 1 | 1 | 20 | 100 | 1.00 | 1.00 | 1.05 |
| 1 | 2 | 81 | 100 | 1.00 | 1.00 | 0.57 |
| 1 | 3 | 85 | 100 | 1.00 | 1.00 | 0.00 |
| 3 | 0 | 0 | 0 | 0.00 | 0.00 | 5.02 |
| 3 | 1 | 3 | 3 | 1.00 | 0.00 | 3.87 |
| 3 | 2 | 15 | 15 | 1.00 | 1.00 | 2.70 |
| 3 | 3 | 20 | 100 | 1.00 | 1.00 | 1.23 |
| 10 | 0 | 0 | 0 | 0.00 | 0.00 | 5.97 |
| 10 | 1 | 0 | 0 | 1.00 | 0.00 | 5.28 |
| 10 | 2 | 0 | 0 | 1.00 | 0.00 | 4.63 |
| 10 | 3 | 0 | 0 | 1.00 | 1.00 | 4.33 |
| 30 | 0 | 0 | 0 | 0.00 | 0.00 | 6.58 |
| 30 | 1 | 0 | 0 | 1.00 | 0.00 | 6.18 |
| 30 | 2 | 0 | 0 | 1.00 | 0.00 | 5.85 |
| 30 | 3 | 0 | 0 | 1.00 | 1.00 | 5.63 |

With corrupted input the strict rule is not safe on short records. It reported a wrong factor in 19 of 480 corrupted or clean cases after 1 day, 3 after 3, 2 after 10 and 0 after 30. The proposition does not cover such input, because its bound is violated.

## Mutation (2.3)

| Cohort | Killed | Survived | Timeout |
|---|---:|---:|---:|
| B, historical operators on the uncertainty module | 94 | 18 | 1 |
| C, new operators on the uncertainty module | 70 | 69 | 1 |
| C, seven modules never mutated before | 89 | 198 | 2 |

Survivors of cohort C: 6 equivalent, 131 test gap or below tolerance, 128 not executed, 2 formatting only. None was removed from a score. The unseen-module cohort could not run `tests/integration`, so the scores of the archive and provenance modules are low estimates.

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
