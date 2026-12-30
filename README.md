# Beyond Panchanga Calculation

[Download v0.1.0](https://github.com/ChiragHariprasad/IKS/releases/tag/v0.1.0) · [Reproduce the results](docs/REPRODUCING.md) · [Software citation](CITATION.cff)

Beyond Panchanga compares Indian lunisolar calendar calculations. It records the astronomical model, source evidence and calendar conventions behind each profile. When two calendars disagree, the software tests which settings can explain the difference and reports which choices remain ambiguous.

Version 0.1.0 includes the Python implementation, tests, React workbench, benchmark inputs, source records and archived results. The paper, its LaTeX project and the original almanac PDFs are excluded. You can inspect the results without installing any software.

## Explore the results

| Question | Where to look |
| --- | --- |
| What did the experiments find? | [Validation report](reports/final_validation/FINAL_TECHNICAL_REPORT.md) and [subsequent corrections](reports/final_validation/TECHNICAL_CLOSURE_REPORT.md) |
| Which entries matched distinct events? | [Event matching audit](reports/final_validation/modern/residuals/event_matching_audit.csv) and [original entry counts](results/processed/e1_saka1946_heldout.json) |
| How did the date selection affect the verifier? | [Random suites](reports/final_validation/verification/closure/corrected_random_suite_metrics.csv), [covering suites](reports/final_validation/verification/closure/corrected_covering_suite_metrics.csv) and [upstream commit pairs](reports/final_validation/verification/closure/prospective_summary.json) |
| Which settings could the method identify? | [Fresh hidden-program cases](reports/final_validation/attribution/hidden_program/table_xiv_compatible_fresh.csv) and [external applications](reports/final_validation/attribution/closure/external_factor_accuracy.csv) |
| Which questions remain open? | [Unresolved issues](reports/final_validation/UNRESOLVED_ISSUES.md) and [evidence map](reports/final_validation/FINAL_CLAIMS_EVIDENCE_MAPPING.csv) |

The modern comparison matched 1,858 printed entries to 1,857 distinct events within type. Both counts include 69 absolute residuals above 30 seconds. The same verifier reliably detected six of 13 retrospective models with random suites and eight with covering suites. None of the 30 upstream commit pairs changed a monitored daily record under the frozen comparator, so conditional recall was undefined.

After 30 dates, the fresh evaluation identified 1,982 of 2,100 factors (94.38%) and recovered all seven factors in 192 of 300 configurations (64%). These figures apply to the tested grid. A surviving value can also be a proxy for a different rule.

## Run the tests

Use Python 3.12 and [uv](https://docs.astral.sh/uv/). From an extracted release or the root of a checkout, run the following commands.

~~~sh
uv sync --frozen --group dev --python 3.12
uv run --frozen python scripts/acquire_references.py --kernel-only
uv run --frozen pytest -ra
~~~

The second command downloads the JPL DE440s kernel if needed and checks it against the [pinned SHA-256](data/external_manifests/de440s_manifest.json). It leaves the archived IMD inputs unchanged. Three optional tests check a local writing project and skip in a public checkout.

## Start the workbench

Start the API after completing the setup above.

~~~sh
uv run --frozen uvicorn beyond_panchanga.api.app:app --port 8000
~~~

In another terminal, use Node.js 22 and npm to start the frontend.

~~~sh
cd frontend
npm ci
npm run dev
~~~

Open [the workbench](http://localhost:5173). Its development server forwards API requests to port 8000.

## Project map

- [Source register](research/source_register/), [source audit](docs/source_audit.csv) and [profiles](data/profiles/) record assumptions and evidence.
- [Python package](src/beyond_panchanga/) contains the astronomy engines, event solvers, calendar rules, verification, attribution, uncertainty analysis and API.
- [Experiment scripts](scripts/) and [protocols](research/) describe the runs. [Raw outputs](results/raw/), [processed results](results/processed/) and the [validation archive](reports/final_validation/) contain the recorded evidence.
- [Tests](tests/), [CI workflow](.github/workflows/repro.yml) and [reproduction guide](docs/REPRODUCING.md) cover setup and checks.

## Citation and data sources

Cite the software using [CITATION.cff](CITATION.cff) and the [v0.1.0 release](https://github.com/ChiragHariprasad/IKS/releases/tag/v0.1.0). Use the release tag when recording which code and results you used.

The project metadata identifies the framework as MIT licensed. [Dependency records](docs/licences.md) and [reference manifests](data/external_manifests/) document third-party sources. JPL assets and India Meteorological Department publications retain their respective terms. The original Saka 1946 Sanskrit publication must be obtained separately for re-extraction. Swiss Ephemeris is an optional external comparison dependency and is separate from the core package.
