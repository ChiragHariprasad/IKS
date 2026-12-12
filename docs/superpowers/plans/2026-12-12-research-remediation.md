# Research Remediation Implementation Plan

**Goal:** Address the consolidated evaluation and establish evidence appropriate to the claims in the manuscript.

**Architecture:** Keep the existing engine, profile, verification and paper-as-code boundaries. First audit the evidence and measurement pipelines; then freeze independent evaluation sets before changing models or reporting results. Treat the evaluation's proposed mechanisms as hypotheses, not established facts.

**Tech stack:** Python, pytest, existing pinned astronomical dependencies and datasets, LaTeX, CSV/JSON manifests.

**Spec:** Consolidated research evaluation supplied in this chat (42-action roadmap and issues AST-01–12, HIS-01–05, EXP-01–19 and STAT-01–08).

## Rules and completion criteria

- Preserve raw data, prior results, negative findings and existing user changes. Do not tune against held-out data or manufacture independent review, benchmark labels, access rights, or external reproduction.
- Each task records the evidence, assumptions, data vintage, run command, outputs and limitations; mark blocked when an external prerequisite is missing.
- Regenerate manuscript numbers from frozen outputs, distinguish exploratory and confirmatory analyses, and align conclusions with the evidence. A passing software test alone does not establish historical or scientific validity.
- Before implementation of each subsystem, refine its interfaces and focused tests against the actual code and available sources; some designs depend on findings from earlier tasks.

## Phase 1: Astronomical correctness (AST-01–12)

- [ ] Audit original mandocca passages and reference epochs in `research/source_register/`, `data/profiles/`, and `src/beyond_panchanga/astronomy/siddhanta.py`; determine whether variants describe distinct epochs, then revise only source-supported profiles and recompute E5. Test epoch and secular drift independently.
- [ ] Diagnose solar bias with matched observer origin, frame, time, light-time and aberration conventions using `astronomy/de440.py`, `benchmark/diagnostics.py`, E1 raw data and independent reference vectors. Report signed residuals by year and sensitivity to each change; never insert an unexplained correction.
- [ ] Reproduce E2 Horizons comparisons in common inertial Cartesian coordinates and matching transformations; archive queries and vectors, then quantify remaining frame effects.
- [ ] Separate a physically consistent modern frame profile from the historical IMD-reconstruction profile in `coordinates/sidereal.py` and profile registry. Freeze the selection before evaluating untouched observations; test reference frames and cancellation.
- [ ] Trace TT root, UT1, UTC and IST paths in `time/scales.py`, `events/solver.py` and benchmark generation; compare independent conversion vectors and identify input EOP vintage. Fixed-TT parity must not be used to exclude civil-time errors.
- [ ] Compare independent root solutions and perturbations at boundaries, record float Julian-date spacing and separate solver tolerance from physical accuracy. Test cycle-exact rational mean motion separately from floating-point true position, including negative epochs.
- [ ] Document classical initial epochs, calendars, constants, meridians, epicycles, sunrise and rounding in source register and profiles. Distinguish continuous approximations from historically attested algorithms; correct verified citations.
- [ ] Correct EOP taxonomy in provenance and manuscript: distinguish time scales and leap seconds, polar motion and observed celestial-pole offsets from theoretical precession/nutation, and accurately document which are applied.
- [ ] Compare Yoga residual estimators and matched longitude-sum residuals; evaluate conversion, interpolation and rounding alternatives. Treat an internal generator mechanism as exploratory until an independent held-out test identifies it.
- [ ] Compare sunrise and sunset predictions jointly for observation-time, noon, iterative and IST-as-UT hypotheses across stations and held-out seasons, with uncertainty for near-zero jitter; factor station coordinates, elevation, horizon and refraction in SMRS sensitivity.

## Phase 2: Independent reconstruction (HIS-01–05; EXP-01–04)

- [ ] Build sourced, independently computed classical reference vectors for each tradition and record epoch, scale, convention and precision; compare with Dershowitz–Reingold and other independently implemented scholarly systems where comparable.
- [ ] Acquire legally usable multi-year IMD and independent almanac references with source URLs, hashes, access dates and publication vintages. Define chronological development, validation and untouched test partitions before model selection; flag unavailable data.
- [ ] Validate all five Panchanga elements and lunar-month assignments, including independently sourced adhika/kshaya months, skipped/repeated tithi and boundary cases. Report sample size and disagreements by element and convention.
- [ ] Obtain independent historical source and compatibility-graph review, recording reviewer, source passage, disagreement and adjudication. No source citation or status label counts as independent validation by itself.
- [ ] Update prior-art matrix and literature search, differentiating documented reconstruction, compatible variation and independent implementation; reclassify integration and rounded-reference tests to match what they demonstrate.

## Phase 3: Verification and statistical design (EXP-05–06; STAT-01–08)

- [ ] Construct a provenance-bearing real-defect corpus and separate development, hardened and untouched mutation cohorts in `verification/`, `experiments/E3_fault_injection/` and `tests/mutation/`; classify equivalents without hiding survivors.
- [ ] Expand independently reviewed legitimate regional/historical variation cases; freeze verifier tolerances on development data. Evaluate standalone, pairwise and leave-one-out components on untouched cases.
- [ ] Report confusion matrices, recall, false-positive rate, uncertainty, event-level denominators and grouped results; use paired and dependence-aware analyses at the appropriate independent unit. State exploratory multiplicity and include intervals for zero observed failures.
- [ ] Explain rounded-reference likelihood and rounding-floor limits; report effect sizes alongside tests and use block/cluster resampling where observations are serially dependent.

## Phase 4: Attribution (EXP-07–12)

- [ ] Specify documented, inferred, unknown and incompatible edges in `attribution/graph.py` and the profile registry; distinguish absent evidence from evidence of incompatibility.
- [ ] State identifiability conditions and represent multiple admissible paths, equal explanations and observational equivalence; abstain when individual contributions cannot be identified.
- [ ] Define the coalition game and weighting for restricted-coalition Shapley or explicitly label the existing method as bundle-level attribution; verify efficiency and behavior on small analytically solvable games and disconnected constraints.
- [ ] Add factorial, constraint-aware and simple baselines, compare with and without Shapley on independently labeled discrepancies from independent implementations. Freeze corpus and scoring before evaluation.
- [ ] Report coverage, selective accuracy, incorrect abstentions, invalid hybrids and clustered confidence intervals; explicitly distinguish author-constructed cases from external ground truth.

## Phase 5: Uncertainty, extensibility and reproducibility (EXP-13–19)

- [ ] Propagate independently justified physical, measurement and model uncertainty; test independently generated near-boundary cases and document GUM limits against nonlinear simulation.
- [ ] Onboard one source-specified algorithmically distinct tradition, not only new parameters; demonstrate its historical procedures and reference vectors before asserting extensibility.
- [ ] Compare semantic output fields with units and justified tolerances in addition to hashes, and independently reproduce on supported OS environments. Publish platform, dependency, data and ephemeris hashes with each run.
- [ ] Benchmark equal workloads with hardware, warm-up, repetitions, precision and dataset sizes recorded. Verify third-party data/code rights and preserve source acquisition manifests.

## Phase 6: Manuscript and release (all claims)

- [ ] Reduce research questions to reconstruction, convention-aware verification and constrained attribution; bind every claim in `docs/claims_ledger.csv` to frozen raw results and qualifications.
- [ ] Revise `manuscript/main.tex`, generated tables and bibliography from verified outputs; remove causal claims unsupported by the comparisons, retain limitations and report unfavorable held-out results.
- [ ] Publish a versioned artifact only when authorized and available: code, legally shareable data, source ledger, experiment manifests, residuals, mutation and attribution corpora, scripts and claims ledger; replace placeholders only with actual accessible identifiers.
- [ ] Run focused tests, full feasible test suite, experiment regeneration and paper build; perform independent scientific and historical review and verify all 12 readiness gates. Record remaining failures rather than claiming submission readiness.

## Initial progress

- Repository inspection: classical solar-apogee secular motion already exists; reference epochs and variant interpretation still require independent source audit.
- EOP provenance now separates observed pole offsets from theoretical nutation, and the corresponding manuscript table is corrected. Broader taxonomy audit remains open; no new astronomical validation is implied.
- The abstract and selected discussion/conclusion statements now qualify Yoga and sunrise mechanisms, and fixed-TT longitude agreement no longer claims to validate civil-time conversion. Other claims still need the full audit.

## Implemented on 2026-12-12

- **Saura epoch audit (AST-01).** Burgess pp. 178 and 210 supply a dated reference. The January 1860 apsis rounds to 77°17′24″ after advancing the Kali-epoch value of 77°07′48″. Four profiles formerly treated the two epochs as a range or a choice. The revised profiles use one epoch value. The regression in `tests/golden/test_burgess_solar_apsis.py` also compares the computed Washington solar longitude with the published value to the printed minute. Independent review of the broader historical reconstruction remains open.
- **E5 rerun.** `results/raw/EXP-E5-UNCERTAINTY-V2/` stores the 96-sample run. Table 9 and figure 8 now exclude the former 7.52-second Saura shift. The 1′ Delhi and Chennai bars in figure 8 now select the matching 1′ inputs. E4 cases HO12–HO14 describe their parameter changes as synthetic. E4 has not been rerun.
- **Archive retry behavior.** A duplicate run ID previously changed existing files before SQLite rejected it. The archive now checks the ID under a database write transaction. A regression checks the manifest, summary and ledger after a rejected duplicate.
- **Manuscript and sources.** The abstract reports the Saka 1948 solar bias alongside lunar agreement. The Horizons discussion leaves the residual's cause open pending the common-frame experiment. The time-scale table now distinguishes the listed quantities from EOP products. Both bibliography files already identify the Billard work as a 1971 EFEO monograph, in agreement with the [publisher's catalogue](https://publications.efeo.fr/fr/livres/764_l-astronomie-indienne-investigation-des-textes-sanskrits-et-des-donnees-numeriques).

## Further work in progress

- **Solar conventions.** `python scripts/audit_solar_residual.py` compares apparent, astrometric and instantaneous geometric geocentric positions at the published TT epochs, using the existing anchored ayanamsa. For Saka 1947 and 1948, apparent solar mean residuals reproduce +0.2339″ and +0.2409″. Astrometric solar residuals are +20.9766″ and +20.6764″, and geometric residuals are +20.9822″ and +20.6743″. Thus switching to either tested convention does not explain the small residual. This sensitivity test uses the existing data and model, and does not determine the IMD convention or isolate the origin of the bias.
- **E4.** The V2 run completed after the Saura correction. The V3 run adds missing-event abstention and produces the same summary as V2. Both archived runs pass artifact hash verification. The benchmark remains author-constructed and its source assignments need independent evaluation.
- **Attribution semantics.** Graph path count no longer implies that an interaction has been measured. Unavailable event values propagate to the path sum and residual. The no-path explanation now identifies the graph and search limit as the scope of the result.
- **Mean-motion arithmetic.** An exact Fraction regression verifies equal fractional turns after one period at positive, zero and negative epochs. The separate true-longitude residual still includes floating-point calculations and needs an independent numerical accuracy study.
- **Time-scale conversion.** Sidereal offsets now use the existing UTC-to-TT conversion rather than the 2026 leap-second offset at all epochs. A J2000 regression tests the five-second difference. The IMD civil-time generation procedure remains independently unverified.
- **Attribution missing events.** Factorial and Shapley methods now abstain when an endpoint or required coalition has no event. The manuscript identifies the reported held-out ablations as rule-based proxies and records the compatibility assumption.
- **Semantic reproducibility.** `repro_runner --include-records` exposes records for explicit field-by-field comparison with caller-specified tolerances. Two Windows subprocess samples of two Saura civil days agree exactly; cross-platform semantic reproduction remains open.
- **Horizons frame audit.** The [Horizons manual](https://ssd.jpl.nasa.gov/horizons/manual.html) documents an approximately -53 mas origin difference for its true-of-date frame relative to IAU 2006/2000A. The paper records this as a candidate explanation of comparable scale. The stored ecliptic-of-date snapshots do not provide the matched inertial vectors needed to confirm it.

## Status after the second session, 2026-12-12

| Items | State | Evidence |
|---|---|---|
| AST-01 | closed for Saura | IMD's own Surya-siddhanta page includes the 387 rev/kalpa motion |
| AST-02, 04 | closed | solar bias = rounding of the printed anchor; separate consistent profile `modern_iau2006_consistent_v1` |
| AST-03 | closed | inertial vectors agree; offset is the of-date frame |
| AST-05, 06 | closed as far as output allows | one clock offset fits all tables; no Yoga-specific error |
| AST-07 | closed for the central station | 730/730 held-out minutes with the Sun's place 5.5 h late |
| AST-08 | open | city tables keep 5-10 s of unexplained scatter after fitting coordinates |
| AST-09, 10, 11, 12 | closed | rational arithmetic gains 2e-5 arcsec; specification and omissions stated; root tolerance bug fixed |
| HIS-01 | partly open | Saura means validated externally; Arya and Ardharatrika are not |
| HIS-03 | open | needs independent Indologists |
| HIS-02, 04, 05 | closed | wording, compatibility states, prior art |
| EXP-01 to 04 | closed, one publisher | Saka 1946 held out; Karana, months, Adhika, repeated and skipped Tithis |
| EXP-05, 06 | closed | 13 published defects; fresh mutation cohort reported as 16.3 % |
| EXP-07 to 12 | closed | identified sets replace E4 in the paper |
| EXP-13 to 15 | closed | physical budget; margin risk tested across engines |
| EXP-16 | open | no structurally different tradition added; claim narrowed |
| EXP-17 to 19 | partly open | Windows and Linux compared field by field; no macOS or second machine |
| STAT-01 to 08 | closed | block bootstrap, frozen hypotheses, event denominators, censored likelihood, bounds frozen on 1948 |

## Third session, 2026-12-12: the three open items

| Item | State | Evidence |
|---|---|---|
| HIS-01 Arya and Ardharatrika | closed for constants, mean motions and the corrections named here | `e1_arya_external.json` (Kali 3600 table, Vararuci's Moon sentences, Khandakhadyaka tables and example), `e1_pancanga.json`. Not covered: the Arya solar correction, and the steps the model leaves out |
| HIS-03 independent specialist | **still open** | cannot be done from here. `research/review_packet/` holds a 95-item form; `scholarly_corroboration.csv` compares 34 constants with published readings |
| AST-08 city sunrise tables | closed | `e1_city_tables.json`: parabola through three hourly altitudes with a two-term Sun, 0 of 4000 minutes missed, 733 of 736 unseen minutes predicted |
| RQ2 method | improved | covering suites: 9 defects instead of 7 with the same 12 days |
| RQ3 method | extended | algorithm choice as a factor |
| Citations | closed | every bibliography entry is cited; enforced by `test_every_bibliography_entry_is_cited` |

Unexplained: a constant of about -2.8 s in the central-station sunrise and sunset table.
