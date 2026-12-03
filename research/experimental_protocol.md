# Experimental Protocol (`E1`–`E7`)

**Protocol Version:** `1.0.0` (frozen prior to final experiment execution)  
**Temporal Window (Modern Benchmark):** `2026-03-22` to `2027-03-21` (full Saka Era 1948 / Rashtriya Panchang year, within JPL DE440s optimal range `2000–2030`) plus selected historical epoch anchor checks (`-3101-02-18` Kaliyuga epoch and `499-03-21` Āryabhaṭīya epoch).  
**Locations:** IMD Central Station (`23°11'N, 82°30'E`), Chennai (`13°04'N, 80°15'E`), Delhi (`28°39'N, 77°13'E`), Kolkata (`22°35'N, 88°23'E`), Mumbai (`18°58'N, 72°50'E`), and Ujjain meridian (`23°11'N, 75°46'06"E`).

## Experiments

- **E1 (Source Conformance):** Evaluate `skyfield_de440s` against parsed IMD PAC 1948 SE daily Tithi/Nakṣatra/Yoga/Karaṇa ending times, Central Station & 4-city sunrise times, and Solar Rāśi ingresses (`en/transist_rasis`), AND verify exact primary-source arithmetic/epicyclic outputs for `arya_paksa_strict_v1` and `saura_paksa_burgess_v1` against derived primary golden vectors. Metrics: MAE, median, p95 event-time error (seconds), angular residual (arcsec), categorical agreement, root residual.
- **E2 (Differential Engine Comparison):** Align `skyfield_de440s` (`DE440s`) and `astronomy_engine_vsop` (`astronomy-engine 2.1.19`) under matched `imd_modern_de440_lahiri_v1` settings, and contrast with unaligned generic settings (`-0.833°` vs `-0.7833°` sunrise, Pūrṇimānta vs Amānta, Lahiri J2000 `23.85709°` vs IMD). Report capability matrix unsupported fields, false mismatch rate before vs after alignment (**H1**).
- **E3 (Fault Injection & Legitimate Variation):** Inject 13 distinct seeded fault classes (`deg_rad_error`, `sign_inversion_elongation`, `missing_mod360`, `wrong_tithi_sector_13`, `wrong_epoch_offset`, `wrong_civil_day_divisor`, `tz_sign_error`, `utc_tt_conflation`, `ayanamsa_sign_error`, `body_swap_sun_moon`, `broken_bracket_root`, `wrong_karana_slot_map`, `wrong_critical_instant`) alongside legitimate convention transitions (sunrise vs midnight, `-0.7833°` vs `-0.833°`, Ārya vs Saura pakṣa). Compare Example-Only vs Hybrid Suite (Source + Property + Metamorphic + Differential) (**H2**). Report precision, recall, F1, false-positive rate on legitimate variations.
- **E4 (Discrepancy Attribution):** Compare `B0` (raw label), `B1` (aligned comparison), `B2` (OFAT), `B3` (unconstrained substitution), and `B4` (proposed compatibility-constrained graph/path attribution) across single-factor, coupled-group, multi-factor, and non-identifiable scenarios (**H3**). Metrics: primary-factor accuracy, multi-factor set accuracy, false historical hybrid rate, interaction residual, unresolved/non-identifiable fraction.
- **E5 (Boundary Sensitivity & Uncertainty):** Stratify dense windows by boundary distance $m(t) \in \{0.05^\circ, 0.2^\circ, 0.5^\circ, 1^\circ, 3^\circ, 6^\circ\}$, sweep timestamp precision ($\pm 1\,\text{s}, \pm 30\,\text{s}, \pm 60\,\text{s}$), coordinate precision ($\pm 1', \pm 5'$), solver tolerance ($10^{-3}\,\text{s}$ to $10^1\,\text{s}$), and *Sūrya-siddhānta* Sun *mandocca* interval $[77.13^\circ, 77.283^\circ]$, keeping discrete conventions as separate scenario branches (**H4**).
- **E6 (Profile Extensibility):** Add `ardharatrike_paksa_v1` after stabilization of Ārya and Saura profiles; log lines added in declarative YAML vs Python core, duplicated logic, and test reuse (**H5**).
- **E7 (Reproducibility & Performance):** Re-execute full benchmark deterministically across independent runs, verify SHA-256 artifact/manifest equality and tolerance compliance, and record median/p95 runtime, peak RSS memory, and events/sec (**H6**).

## Statistical Analysis Plan

- Primary unit of clustering for bootstrap 95% CIs (`n_boot = 2000`, fixed seed `20261204`): **event boundary / lunation** (never treating correlated sub-hourly samples around a single boundary as independent).
- Paired exact differences reported for `B4` vs `B0–B3` and Aligned vs Unaligned comparisons.
- All experiment seeds and configurations stored alongside raw Parquet tables in `results/raw/`.
