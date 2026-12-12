# Technical closure and evidence extraction

13 December 2026 · Working-tree candidate · No publication or manuscript changes

## Verification

**The historical 5-to-9 claim becomes 5 to 8 out of 13.** The structural rule has no Saka 1946 hit for the negative-epoch defect. Its seven epoch probes are separate tests. Covering dates alone reach eight reliable detections here. Adding structural checks to those suites provides no additional reliable detection.

| Check | Random expected | Random reliable | Covering expected | Covering reliable |
|---|---:|---:|---:|---:|
| Golden | 6.3924 | 4 | 7 | 7 |
| Original property | 0 | 0 | 0 | 0 |
| Metamorphic | 0.9512 | 1 | 1 | 1 |
| Differential | 7.3938 | 5 | 8 | 8 |
| Structural | 4.5891 | 3 | 5.111 | 5 |
| Original without structural | 7.4175 | 5 | 8 | 8 |
| Original full | 7.5542 | 6 | 8 | 8 |
| Development property alone | 3.7811 | 3 | 4.077 | 4 |
| Development without structural | 7.5542 | 6 | 8 | 8 |
| Development full | 7.5542 | 6 | 8 | 8 |

Random probabilities use sampling without replacement from 365 dates. Covering probabilities use the original 2,000 greedy suites of 12 dates and seed 20261212. Reliable means at least 0.95. The corrected replay also incorporates the earlier transcription repairs. The original property suite remains separate from development checks. [Random subsets](verification/closure/corrected_random_suite_metrics.csv) and [covering subsets](verification/closure/corrected_covering_suite_metrics.csv) include the omitted layers, individual probabilities, overlaps and lost detections. The historical full suite has 546 defect-date hits unique to one layer and 1,042 shared hits. Five defects have no hit.

## Upstream applicability

All 30 pairs executed across three frozen populations with zero changed daily records under the frozen comparator. Conditional recall is undefined. The original 15 upstream consequences include 13 pairs with named pre-only failures and two import failures confirmed by loading the updated tests against their parents. The missing imports were mean_longitude and moonset_jd. No computational trigger is asserted for failed reproductions. The [matrix](verification/closure/prospective_applicability_matrix.csv) records the available exact fixture bodies, changed functions and field scope. It separates original from development reachability. Seventeen corrected revisions had some flag. Without a clean truth label this is a flag rate, not an established false-positive rate.

Retrospective development used 29 four-day windows across 11 revisions, including polar stations and controlled zero-phase fixtures. Ten revisions changed raw fields. Of 21 changed windows, 18 passed the one-second observability criterion or changed discrete outputs. Nine had pre-only flags across five revisions and nine did not. A flag within a window need not identify the specific bug. The property, structural and eastward metamorphic rules were unchanged. New sites lack frozen differential bounds and golden references.

No independent cohort qualified. The public HEAD matched the examined snapshot. The three second-cohort Node pairs were already evaluated, including targeted probes. All new-cohort rates remain unavailable.

## Attribution

The direct and cached Library calls shared the production spline model. All 564 comparisons matched exactly on six dates across all factor values. All 120 prefix masks and reports agreed. The [exclusion ledger](attribution/closure/bound_violation_examples.json) records first violations for 7,660 eliminations. Empty sets abstained, reversed axes preserved reports, and masks remained fixed. Missing month is optional. Normalization drops missing tithi records and the low-level comparator requires a tithi index. A separate cusp control verified the 0.05 degree guard. The month guard combines distances in days and scaled sign distances in degrees under one heuristic threshold. Its units warrant caution. No production rule was changed.

The extended grid contains 35,200 cases. Original dates were retained and 88 short schedules were extended within their original year windows. All 15,488 overlapping short rows matched on size and reported values. Rejections at 1, 3, 10 and 30 observations were 1,704, 2,674, 3,497 and 4,031 of 8,800 respectively, including controls. Bounds remain 40 seconds for events and 36 for sunrise. Neither sign of a one-arcsecond shift was rejected after 30 observations. For +1 arcsecond, 86 of 100 cases reported a listed sidereal value. This reflects finite resolution. Error curves count any reported off-grid factor separately from unaffected-factor mistakes.

| External configuration | 1 | 3 | 10 | 30 |
|---|---:|---:|---:|---:|
| Application default | 32 | 8 | 8 | 8 |
| Engine default | 32 | 8 | 8 | 8 |
| Raman application | 32 | 0 | 0 | 0 |
| Webresh | 16 | 4 | 4 | 4 |

Counts are surviving joint configurations. Across 112 factor-prefix cells there were 22 exact agreements, 26 proxy reports, 43 ambiguities and 21 rejected cells. No complete external configuration has exact grid semantics. The [factor table](attribution/closure/external_factor_accuracy.csv) distinguishes selector agreement from semantic agreement.

Raman observation 2 at JD 2461235.5 retains the intercalary name externally. All 16 Purnimanta candidates advance the month and fail. Observation 3 at JD 2461263.5 advances the regular month externally. The remaining 16 Amanta candidates fail the month label and eight also fail the tithi label. Both Raman realizations start at 22.410791 degrees at J2000. The application uses quadratic precession and the grid distinguishes true and mean precession through nutation. The [trace](attribution/closure/raman_elimination_trace.csv) isolates the month rule. No fitted adjustment was made.

## Inference and uncertainty

**Withdraw confirmatory likelihood-ratio p-values, including adjusted values.** The archived statistics are 2.486 for 1946, 7.106 for 1948 and 10.563 jointly. Translated printed residuals do not preserve the possible minute values conditional on the calculated phases. [Controls](statistics/closure/synthetic_controls.csv) with serially dependent common shocks and fresh minute rounding exceeded the archived 28-day cutoff in 1 of 60 shared-offset and 60 of 60 separated-offset cases. Fixed-cutoff transfer cannot validate the size of the refitted test. The 7, 14, 28 and 56 day null summaries remain diagnostic. The 1946 Yoga minus Tithi estimate is −2.582 seconds with 28-day block 95% interval [−5.006, −0.113] and simultaneous interval [−5.875, 1.107]. [All effect intervals](statistics/dependence/block_bootstrap_results.csv) are preserved.

All 36 physical-budget comparisons passed within 0.01 seconds, maximum absolute difference 0.00374 seconds or less. Correlated-input propagation is unsupported. Historical held-out mutation tests omitted the dedicated uncertainty tests included in the baseline test log. The 169/195 covered statements cannot establish killing power. Exact historical shell commands and environment equivalence are unavailable. Nine survivors were reviewed across functions without removing any from the denominator. The dispatch mutant completed and was killed after 377.4 seconds under the longer limit. The original result remains **70 killed, 69 survived, one timeout in 140**.

## Freeze

The full suite passed 84 tests with one Starlette deprecation warning. Of 121 indexed historical and replay files, 120 matched. The original 599-byte mean-Moon findings note matches the prefix of the extended note. No indexed numerical change was found. This was an integrity comparison, with no repeat of successful historical experiments. The +8.6103 arcsecond Saura discrepancy and the 256 versus 257 arcminute mismatch remain unresolved.

The [ledger](CLOSURE_STATUS.csv) retains 47 original entries. Of 21 partial entries, one is technically complete, five complete within scope, four scientific discrepancies, four external dependencies, three optional deferrals and four blocked. Historical provenance remains incomplete. The [bundle](independent_review_bundle.zip) contains every explicitly requested artifact and the closure outputs. SHA256SUMS covers its payload.

A separate concurrent study named S52-likelihood-ratio-size was marked running during capture. Its mutable manifest and any later output are outside the closure checksums and inference. Its working-tree state is recorded in the patch.

The inherited baseline names 60d666e. HEAD advanced externally during the session. The [freeze manifest](FINAL_FREEZE_MANIFEST.json) identifies the actual dirty snapshot and its hashes. The patch includes tracked changes and new source and evidence files, excluding duplicate bundle copies and self-referential freeze metadata. No commit, push or publication was performed by the closure scripts.
