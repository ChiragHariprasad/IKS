# Reproduce the validation package

Run from the repository root using the Python interpreter for the pinned environment. The commands below use PowerShell and the existing `.venv`. Use `uv sync --locked` if the environment needs to be recreated. The file `baseline/environment.json` records the original dependencies, kernel and inputs.

```powershell
$py = '.venv/Scripts/python.exe'
& $py scripts/final_validation/run.py verify
& $py scripts/final_validation/run.py baseline
& $py scripts/final_validation/run.py 1.4 --resume
& $py scripts/final_validation/run.py phase:4 --resume
& $py scripts/final_validation/run.py 5.1 --resume
& $py scripts/final_validation/run.py 6.2 --resume
& $py scripts/final_validation/run.py longitude --resume
& $py scripts/final_validation/run.py unify --resume
& $py scripts/final_validation/run.py 7.1 --resume
& $py scripts/final_validation/run.py 9.1 --resume
& $py scripts/final_validation/run.py plots
& $py scripts/final_validation/run.py summarize
& $py scripts/final_validation/run.py verify
```

Individual implemented experiment targets are `1.1`–`1.5`, `2.3B`, `2.3C`, `3.1`–`3.6`, `4.1`–`4.7`, `5.1`–`5.3`, `6.1`–`6.3`, `7.1`, `8.1`–`8.9`, `9.1`, and `9.2`. Additional entries are `longitude`, `exceptional-months`, `platforms`, and `mutation-exact`. Consult [the task ledger](EXECUTION_STATUS.csv) for the scope attained by each command.

Some investigations share a runner. The residual build needs the prior ingress CSV. Inference consumes the residual Parquet file. The historical parser and ingress extraction need Poppler `pdftotext` and the original PDF at `tmp/pdfs/imd_1946_sanskrit.pdf`. Upstream defect runners need the original repositories under `tmp/external` and a compatible Swiss Ephemeris Python package. The attribution audit needs the same Swiss Ephemeris package. The historical mutation development runner needs the preserved earlier uncertainty module at `tmp/final_validation_cache/analysis_original.py`.

The `unify` target combines the central-station timing residuals, month traces, Nirlon points and city bulletin clocks. Run it after the month and longitude experiments. Earlier timing experiment manifests hashed the file now retained as `modern/residuals/central_station_events.parquet`, before additional observation classes were added to `all_events.parquet`.

The suite command writes a new test attempt under `tmp/final_validation_cache/test_replays`. The captured baseline and the reported regression runs remain preserved. These are working-tree replays. Recreating the original baseline requires the original file versions documented in the baseline capture.

Calendrica uses the authors' pinned repository in `tmp/external/reingold_calendar-code2` and an unpacked Fedora SBCL binary and core under `tmp/final_validation_cache/sbcl/unpacked`. The reference and platform commands use `FV_WSL_DISTRO` and `FV_LINUX_PYTHON` to override the recorded environment. See the manifests for exact source hashes and subprocess commands. For the historical mutant compatibility subset, run `scripts/final_validation/historical_uncertainty_mutants.py --compatible` with the pinned interpreter.

Isolated historical replays use `replay:arya`, `replay:classical`, `replay:pancanga`, `replay:heldout`, `replay:mechanisms`, `replay:city`, `replay:horizons`, `replay:dependence`, `replay:budget` and `replay:blackbox`. Each attempt has independent stdout, stderr and output under `reproducibility/replays`. PANCANGA requires a functioning Perl and the local 3.14 distribution. To replay the Swiss Ephemeris benchmark in an otherwise pinned environment, supply a compatible installed package in `FV_EXTRA_PYTHONPATH` or use `uv run --locked --with pyswisseph==2.10.3.2 python scripts/final_validation/run.py replay:blackbox`.

`--resume` reuses a successful experiment or a comparable isolated run. Without it, isolated replays append an attempt. Other individual experiment runners write canonical filenames. Copy the corresponding output and manifest before deliberately repeating an existing experiment. The fault context and upstream predictions are cached under `tmp/final_validation_cache`. Clear only the relevant cache after changing its source inputs. The pending full fresh-mutant grid has no per-mutant checkpoint.

The report index covers every delivered file except the index itself. Run `summarize` after regenerating evidence or plots to refresh its hashes. The numerical summaries for residuals, inference, attribution and label-flip calibration can be traced to their per-observation CSV or Parquet inputs.
