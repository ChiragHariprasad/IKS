# Frozen protocol: Saka 1946 (2024-25) held-out evaluation

Written 2026-12-12, before any model residual was computed against the Saka 1946
daily tables. The PDF had been opened to find out which quantities it prints, and
its Surya-siddhanta mean-longitude page (printed p. 186) had already been compared
with the classical profiles, so that page is **not** part of the held-out set.
This is an internal freeze (file hashes below), not an external registration.

## Data
`Rashtriya Panchang` (Sanskrit), 1946 SE, IMD Positional Astronomy Centre:
396 consecutive civil days, JD(0h) 2460390.5-2460785.5 (21 March 2024 - 20 April 2025).
Primary window: the 365 days of Saka 1946. All parsed endings are used, not only the
first ending of a day. No record is removed because of its residual; parse failures are
counted and reported.

## Frozen configuration
Profile `imd_pac_variable_ayanamsa_de440_v1`, engine `skyfield_de440s`, anchored at
22 March 2026. No parameter is refitted to Saka 1946. The physically consistent
IAU 2006/2000A ayanamsa is evaluated as a secondary model and may not replace the
primary one because of this evaluation.

## Hypotheses, all derived from Saka 1947/1948 data
| id | statement | confirmed when |
|---|---|---|
| C1 | Tithi and Nakshatra endings are reproduced at the minute-rounding floor | >= 99% matched within 7.2 min, and the 95% block-bootstrap CI of MAE overlaps [14, 16] s |
| C2 | Yoga endings carry a more negative offset than Tithi endings (1948 contrast -2.9 s) | 95% block-bootstrap CI of mean(Yoga) - mean(Tithi) lies below 0 |
| C3 | The 2026 anchor extrapolates to the printed true ayanamsas of 2024 | every printed value reproduced within 1" |
| C4 | Solar minus lunar longitude bias is +0.239" | 95% CI contains 0.239" and excludes 0 |
| C5 | Lunar residual is proportional to lunar speed (slope -0.28 s) | 95% CI excludes 0, same sign |
| C6 | Sunrise/sunset use the solar position of an instant 5.5 h later than the event (IST read as UT) | lowest interval-censored negative log-likelihood of: event instant, local noon, event + 5.5 h |
| C7 | Karana endings behave like Tithi endings | as C1 |
| C8 | Sunrise Tithi labels and Amanta month names are reproduced | 100% after documented printing errors |

Inference: circular block bootstrap, 28-day blocks, 4000 draws, seed 20261212.
Eight hypotheses are tested, so the simultaneous (Bonferroni, 99.375%) intervals for
C2, C4 and C5 are reported next to the 95% intervals.

## SHA-256 at freeze
```
858d8e97ad430e5ef3e703491d2404007eb183ae018cfa6d7d7ab049a45c7681 *src/beyond_panchanga/coordinates/sidereal.py
f0af8005820727faaade4f2bb666e8e8bfec0e0b24526e892f746eb6abda34f7 *src/beyond_panchanga/astronomy/de440.py
ec62a11fc37e872953edd4c048db60aadf16910168077317da89258c60e743ed *src/beyond_panchanga/events/solver.py
4704a37f1fead1eee0c697ca89ac396ab0af971ae4a4c460b944b1adff7bc088 *src/beyond_panchanga/calendar/assignment.py
28e25d4a60cb2379130565df2b96632855ac08517dbafbbe46cde3b91bc09f34 *data/profiles/imd_pac_variable_ayanamsa_de440_v1.yaml
152c306676703b698d8bfb0ba9ce717dfaa5cc9a02e8cd1757e90fb385c6dc70 *data/external_manifests/SanskritRP2425.zip
6e24a62c9444ec018956b1a79c917315ca82b0a5c255173d03d4224d3c2264d9 *tmp/pdfs/imd_1946_sanskrit.pdf
```

## Deviations and additions after the freeze
1. The relative tolerance of the root solver was corrected (it had been scaled by the Julian Date). Events move by at
   most 5 ms. `events/solver.py` therefore no longer has the hash above.
2. `coordinates/sidereal.py` gained a second ayanamsa model. The frozen model in that file is unchanged.
3. C6 was first computed by shifting the Sun's right ascension and then, equivalently, through declination and equation
   of time. The first form adds a constant of about 54 s. Both give a joint negative log-likelihood of 0.0 for
   "event + 5.5 h" and above 150 for the alternatives.
4. One printed noon (10 December 2024) is a whole minute off and is listed, not used, in the one-second noon statistics,
   which were not part of any hypothesis.
5. Outcome: C1, C3, C4, C6, C7, C8 confirmed; C2 excludes zero at 95% but not at the simultaneous level; C5 inconclusive.
