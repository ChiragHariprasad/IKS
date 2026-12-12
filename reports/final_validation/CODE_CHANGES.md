# Code changes

## Confirmed production metadata correction

- `data/profiles/saura_paksa_mean_only_v1.yaml` maps the Kali epoch solar apogee to status `inferred` under existing evidence assertion EV-SS-05. The value 77.13° and secular rate 387 revolutions per Kalpa are the same source values used by the corresponding Saura profiles. The registry audit recomputes all evidence partitions and verifies the apogee propagation. [Audit results](classical/profile_audit/mandocca_regression_results.csv)

## Verification corrections

- The workspace already contained `scripts/final_validation/faultlib.py`, `verification.py`, `defects.py` and `src/beyond_panchanga/verification/contracts.py` when this execution began. Evidence from those changes is included. The corrected structural replay restricts detections to dates under test and the strengthened output contract is separate from the original astronomical property layer. [Epoch trace](verification/negative_epoch/structural_detection_trace.json) · [Output contract cases](verification/property/false_positive_results.csv)
- The mutation harness previously expected its reporting marker at the beginning of a line. Pytest could append it directly after its failure progress character and the harness classified a genuine test failure as invalid. The harness now emits the marker on a separate line. One development mutation of the sunrise grid is the reproducing example. The suite runs controls against unmodified source and records timeouts separately. [Development rows](mutation/development_mutants.csv)

## Tests

- The workspace already contained the independent uncertainty reference suite, strengthened output-contract tests and identified-set property tests. The 84-test regression includes these suites. Additional scientific diagnostics in the scripts assert their predeclared references and conditions, including stable interval probabilities, published-profile propagation, and the coverage of the candidate grid. [Final test log](reproducibility/test_execution.log)

## Research infrastructure

- `replays.py` runs the repository's existing experiments in isolated copies, stores each attempt separately and hashes both sides of the JSON comparison.
- `classical.py` and `profile_audit.py` export historical comparisons and metadata consistency directly from model values.
- `ingresses.py`, `residuals.py` and `months.py` extract and match the reference values and record event and month traces.
- `inference.py`, `clock_models.py`, and `longitude_dependence.py` implement stable interval probabilities, fixed-development clock tests and civil-day dependence estimates.
- `interpolation.py`, `anchor.py`, and `exceptional_months.py` reconstruct raw interpolation, angular timing perturbation and kshaya evidence. The diagnostics leave production algorithms unchanged.
- `calendrica_adapter.lisp` and `calendrica.py` run the authors' original Common Lisp implementation. The adapter uses double-precision output formatting. The original single-precision formatting attempt is preserved.
- `alignment.py` measures both convention-alignment tiers with the frozen tolerances. `label_flip.py` recomputes risk and its matched-TT sensitivity. `physical_budget.py` reports per-input and combined physical uncertainty.
- `attribution_audit.py`, `hidden_program.py`, `external_attribution.py`, `near_miss.py`, `outliers.py`, and `scalability.py` run the finite-grid audits and new attribution comparisons. `platform_replay.py` runs matched scientific packages on Windows and WSL.
- `historical_uncertainty_mutants.py` reconstructs all 130 historical uncertainty mutations from the original source and operator map. The full strengthened test selection fails on the unmutated historical version and has no valid mutation score.
- `common.py` fingerprints test and JavaScript experiment source and records the current execution command. `run.py` and `summarize.py` provide the package entry point, numerical summary, task ledger and artifact index.

The starting working tree already carried tracked and untracked changes. The only additional tracked edit is the mean-only Saura metadata, with two lines replaced. The early integration runs also changed SQLite file bytes in the ignored run registry during their synthetic insert/delete smoke test. The test runner now isolates these writes. Compare [the starting state](baseline/repository_state.txt) and [the final status](reproducibility/final_git_status.txt) to distinguish inherited changes from the final validation files.


## Closure review, 13 December 2026

The scripts under scripts/final_validation/closure_*.py add evidence extraction, retrospective adapter windows, independent checks and packaging. They leave the production engines, strict estimator, manuscript, profiles and frozen mutation counts unchanged. The historical logs and earlier ledger remain in place.

Run with the project Python 3.12 environment and compatible pyswisseph on PYTHONPATH. The script order is closure_long, closure_metrics, closure_attribute, closure_stats, closure_timeout, closure_pairs, closure_uncertainty, closure_audit and closure_freeze. The adapter is imported. The long run reuses per-case checkpoints under tmp/final_validation_cache/closure for this snapshot only. Use a fresh cache if source inputs change. The full test command is recorded in the manifest.
