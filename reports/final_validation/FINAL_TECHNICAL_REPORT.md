# Final technical validation

The baseline was captured on `main` at `60d666e25a8196adafecc615f4d681282b6df16e` with pre-existing local changes.
Task counts across 47 requested tasks are 26 completed, 21 partial.
See [the execution ledger](EXECUTION_STATUS.csv) for the evidence and unfinished subparts of each task.

## Confirmed corrections

The Kali day-count mutant changes only negative, non-integer elapsed dates. Seven fixed epoch probes were previously counted against every Saka 1946 date. The corrected replay counts zero changes on those 365 dates and keeps the boundary evidence separate.
The original property suite checked astronomical state. The strengthened contract tests the published indices, calendar state and ordering. It detects five known transcriptions, including weekday 7 and month 0. Full-suite expected detections remain 7.5542 of 13 after the epoch accounting correction.
The mean-only Saura profile's epoch solar apogee is linked to inferred evidence EV-SS-05. Its former disputed field status was stale. The numerical epoch value and 387 revolutions per Kalpa were verified across the Saura profiles.

## Numerical and statistical evidence

The source-fixed Saura Moon differs by +8.6103 arcseconds from the printed table. The page also has conflicting Gregorian year labels. No tested shared offset resolves the five elements jointly.
The 60° lunar Khandakhadyaka row has a +0.6062 arcminute residual. Vararuci RMS is 0.45454 arcminutes with the source-fixed model and 0.41503 after a one-parameter fit to the same 30 observations.
The authors’ original Calendrica code ran on 33 published date inputs and 2,000 deterministic dates. The like-for-like lunar longitude maximum difference was 4.10×10⁻¹⁰ arcseconds. The source-fixed Saura lunar longitude differed by up to 550.60 arcseconds under its distinct apsis constant.
Saka 1946 and 1948 solar ingress comparisons matched 25 printed entries per profile. The IMD-compatible mean absolute residuals are 15.1956 and 11.7478 seconds, respectively. Neither profile has an ingress outside the ±30-second interval.
Convention alignment reproduces 100% to 1.1009% 12-day false-alarm probability across independent ephemerides with shared calendar rules. The shared-engine tier is 100% to 0%.
Among two million label-flip instants the native-clock model expects 176.35 flips and observes 127. Aligning the model clocks at common TT reduces the count and still overpredicts in the risky subset.

In a fresh 300-configuration cohort the identified set recovered 192 configurations completely after 30 days and reported 1,982 factors without observed errors. Best fit reported 15 errors on the same factors. Both external applications ran at their pinned versions. Three of four evaluated configurations retained candidates after 30 days.
The 28-day calendar-block interval for the Saka 1946 Yoga minus Tithi signed difference was about [−5.01, −0.11] seconds at 95% and [−5.88, +1.11] seconds under the eight-hypothesis adjustment. The full censored-likelihood null calibration remains unresolved.

## Regression

Baseline tests passed 57 of 57. Final tests passed 84 of 84.
Uncertainty coverage moved from 86.67% statements and 35.00% branches to 100.00% and 100.00%.
10 legacy script runs produced comparable JSON, with 10 exact parsed-JSON matches.
All three engines produced equal quantized digests across Windows and Fedora WSL on 120 days per engine with matched scientific libraries. The strict digests differed at rounding-scale angles. The two runtime environments shared one physical host and used different Python minor versions.
The early in-place integration run changed the ignored run registry's SQLite file bytes as part of its synthetic insert/delete smoke test. The reproduction entry point now runs tests in a snapshot to isolate that side effect.
Inspect [the numerical before/after evidence](BASELINE_COMPARISON.csv) and [the artifact index](ARTIFACT_INDEX.csv) for raw outputs.

## Outstanding work

See [the unresolved issues](UNRESOLVED_ISSUES.md) for missing external sources, additional attribution experiments and unresolved model effects. Existing manuscript artifacts and failed experiment attempts remain available.

See [the reproduction commands](REPRODUCE.md) for running and verifying the delivered package.
