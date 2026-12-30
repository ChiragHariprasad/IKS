# Reproducing v0.1.0

## Check the download

Download [IKS-v0.1.0-code-and-results.zip and SHA256SUMS](https://github.com/ChiragHariprasad/IKS/releases/tag/v0.1.0) into the same directory. Run the following in a shell with GNU coreutils.

~~~sh
sha256sum -c SHA256SUMS
~~~

In PowerShell, compare the hash printed by the first command with the value in the second.

~~~powershell
Get-FileHash .\IKS-v0.1.0-code-and-results.zip -Algorithm SHA256
Get-Content .\SHA256SUMS
~~~

The named ZIP includes a per-file manifest. After extraction, run `sha256sum -c FILES.sha256` from the folder containing the README, before changing any files. GitHub's automatic source archives have separate archive hashes.

## Read the archived results

The [original processed runs](../results/processed/) retain the entry counts and the [validation archive](../reports/final_validation/) includes the later audits. In the archive, use `modern/residuals` for the event audit, `verification/closure` for the corrected replay and `attribution/hidden_program` for the fresh cases. The [closure report](../reports/final_validation/TECHNICAL_CLOSURE_REPORT.md) explains corrections to earlier analyses.

The archive preserves the original study records. Its older inventories, patch logs, internal commit IDs and checksums describe working files at the time of each run. Some entries refer to local TeX files or earlier versions of results. The historical `verify` target compares against that earlier inventory and will report differences on this release. Use the release checksums above for the distributed files. Use tag `v0.1.0` for a stable checkout.

## Repeat a calculation

Follow the [setup instructions](../README.md#run-the-tests) first. Run commands from the project root in a separate working copy. The experiment driver resets its local run database and writes generated outputs, which can replace files in `results/`. Keep an untouched download for comparison.

~~~sh
uv run --frozen python scripts/run_all_experiments.py
~~~

Run individual studies as needed.

~~~sh
# Historical profiles and external examples
uv run --frozen python scripts/validate_classical_engine.py
uv run --frozen python scripts/validate_arya_external.py

# Modern almanac and timing comparisons
uv run --frozen python scripts/evaluate_saka1946_heldout.py
uv run --frozen python scripts/analyze_residual_mechanisms.py
uv run --frozen python scripts/reproduce_city_tables.py
uv run --frozen python scripts/compare_horizons_frames.py
uv run --frozen python scripts/analyze_uncertainty_budget.py

# Retrospective verification and mutation testing
uv run --frozen python scripts/run_fault_study.py
uv run --frozen python scripts/run_ast_mutation.py --pre-hardening --held-out
~~~

The [holdout protocol](../research/heldout_saka1946_protocol.md) records the evaluation design. The [archived reproduction notes](../reports/final_validation/REPRODUCE.md) give individual validation targets and their external requirements. Some runs depend on local copies of historical software, original inputs or platform-specific environments. See the [limitations](../reports/final_validation/UNRESOLVED_ISSUES.md) before interpreting the comparisons.

## Optional external references

- For fresh Saka 1946 extraction, obtain the original archive identified by the [IMD manifest](../data/external_manifests/imd_1946_sanskrit_manifest.json), install Poppler and run `uv run --frozen python scripts/parse_imd_1946.py data/external_manifests/SanskritRP2425.zip`. The processed vectors are already included.
- For PANCANGA 3.14, obtain the program separately and run `uv run --frozen python scripts/compare_pancanga.py PATH` with Perl available.
- To run the separate Swiss Ephemeris comparisons, use `uv run --with pyswisseph==2.10.3.2 python scripts/run_blackbox_attribution.py` and `uv run --with pyswisseph==2.10.3.2 python scripts/check_lahiri_definition.py`. These commands use an additional dependency outside the core project.

## Working with an older clone

The public history was rewritten to remove paper files. Preserve any local edits separately, then clone [the repository](https://github.com/ChiragHariprasad/IKS) into a new directory. Reapply only the code or result changes you need. Merging or pushing an old branch can restore the removed history.
