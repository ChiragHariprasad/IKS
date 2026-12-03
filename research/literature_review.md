# Literature Review and Baseline Code Audit

## 1. Algorithmic Foundations: Dershowitz and Reingold (2007, 2011)

Dershowitz and Reingold (*Calendrical Calculations*, 3rd ed., Ch. 9 and 18 [R2, R3]; "Indian Calendrical Calculations," 2011 [R1]) establish formal computational algorithms for both arithmetical mean-motion ("Old Hindu") and epicyclic true-position ("Modern Hindu") solar and lunisolar calendars. Their formalism characterizes:
- continuous day counts (*ahargaṇa*) referenced to the Kaliyuga epoch;
- true solar/lunar longitudes via *Sūrya-siddhānta* epicyclic equations;
- local sunrise computation, critical-instant Tithi assignment, lunar month naming, and *adhika*/*kṣaya* intercalation rules.

**Scope implication:** Computing the five Panchanga elements, sunrise, or standard true/mean lunisolar algorithms is established baseline science. Our framework uses Dershowitz and Reingold as a formal reference and isolates the open research gap: explicit W3C PROV passage-level evidence, separation of engine capabilities from profile definitions, formal profile compatibility constraints, hybrid verification distinguishing defects from valid variation, and compatibility-constrained discrepancy attribution.

## 2. Historical Astronomy & Source Discipline: Cidambi, Montelle, and Plofker (2024)

Cidambi, Montelle, and Plofker (*J. Hist. Astron.*, 2024 [R4], DOI `10.1177/00218286241241812`) analyze the 1520 CE *Graha-lāghava* of Gaṇeśa Daivajña and explicitly contrast canonical *pakṣa* parameter tables across *Ārya-pakṣa*, *Ārdharātrika-pakṣa*, *Brāhma-pakṣa*, and *Saura-pakṣa*. Crucially, they demonstrate that *Graha-lāghava* blends parameters from earlier schools with secular adjustments (*cakra* = 4,016 days, ~11 years), proving that:
1. Canonical schools cannot have parameters mixed arbitrarily across traditions without constructing historically unattested hybrids.
2. Secondary parameter tables alone do not supply every equation, initial longitude, or day-assignment convention needed to execute an entire regional calendar.

Primary textual audits of *Āryabhaṭīya* (Clark 1930 [R19]; Shukla & Sarma 1976 [R20]) and *Sūrya-siddhānta* (Burgess 1860 recension [R18]) confirm this asymmetry: *Sūrya-siddhānta* Ch. 1, 2, and 14 explicitly specify Tithi (`720'`), Nakṣatra (`800'`), Yoga (`800'`), the 60-slot Karaṇa mapping (`SS 2.67–69`), and full-moon month naming (`SS 14.15–17`), whereas *Āryabhaṭīya* specifies mean motions, Kaliyuga epoch at Laṅkā sunrise, Sun *mandocca* (`78°`), and constant epicycles (`13.5°` Sun, `31.5°` Moon), leaving Yoga enumeration, Karaṇa sequence, and *Amānta*/*Pūrṇimānta* naming unspecified (`unresolved` in a strict primary-text profile).

## 3. Published and Open-Source Panchanga Software Audit

An empirical repository and dependency audit conducted in this project established exact baseline dependencies, licenses, and commits:

1. **VedicDateTime** (Bokde et al., *MTAP* 2024, CRAN `v0.1.9` [R5]): GPL ($\ge 3$) R package implementing Tithi, Vāra, Nakṣatra, Yoga, Karaṇa, Rāśi, and inverse Lagrange interpolation. CRAN metadata confirms `Imports: swephR` (Swiss Ephemeris C wrapper).
2. **webresh/drik-panchanga** (`master` commit `325c7f37c01131d1a159d9db1cc3a2e70822ee13`, 2014-05-13 [R13]): Python library implementing observational *Drig-ganita* Panchanga and *Amāvāsyānta* months via `pyswisseph` (Swiss Ephemeris).
3. **jyotisham/jyotisha** (`master` commit `9a27ae5c52053bd5c1d5e73a0cc4a9dcdcad2299`, 2026-12-03): MIT-licensed Python repository whose `requirements.txt` depends on `pyswisseph==2.10.3.2`.
   *Critical audit finding:* `VedicDateTime`, `webresh/drik-panchanga`, and `jyotisham/jyotisha` all wrap the exact same underlying Swiss Ephemeris C library; agreement among them does not constitute independent astronomical ephemeris evidence.
4. **surendrajat/panchang** (`main` commit `3945f8385d93adf62614373a73ee4cb50b229a09`, 2026-06-25 [R14]): AGPL-3.0 offline-first Svelte/TypeScript PWA powered by `astronomy-engine@2.1.19` (MIT, VSOP87/NOVAS-derived, independent of Swiss Ephemeris). Its `docs/METHODOLOGY.md` transparently documents Lahiri ayanāṃśa (`23.85709°` at J2000), sunrise anchoring, bisection end times, and Drik reference fixtures. However, it does not represent classical *Siddhāntic* *pakṣas*, field-level W3C PROV provenance, compatibility constraints preventing invalid hybrids, fault-injection verification, or GUM/scenario uncertainty separation.

## 4. Official Ephemerides and Contemporary Almanacs

- **JPL DE440/DE441** (Park et al., 2021 [R7]): DE440 (`de440s.bsp`, covering ~1849–2150) provides the highest-precision contemporary dynamical reference for the 2000–2030 validation window; DE441 trades current-century lunar-core accuracy for multi-millennial span.
- **IMD Rashtriya Panchang** (Saka Era 1948 / 2026–27 A.D., Positional Astronomy Centre, Kolkata [R6]): Retrieved directly from `https://packolkata.imd.gov.in/panchang/en/`. Explicitly defines Central Station (`82°30'E`, `23°11'N`), IST (`UT + 5h30m`), upper-limb sunrise with horizontal refraction `31'` plus solar semidiameter `16'` (`47'` total, `-0.783333°` vs. generic `-0.833°`), and 1 Chaitra 1948 SE ayanāṃśa (`24°13'30"`), plus station tables for Chennai, Delhi, Kolkata, and Mumbai.

## 5. Verification, Provenance, Attribution, and Uncertainty Literature

- **Metamorphic testing** (Segura et al., *IEEE TSE* 2016 [R9]): Addresses the test-oracle problem through input transformations with known output invariants (e.g., Tithi invariance under uniform ayanāṃśa shift; sunrise shift under observer longitude change).
- **W3C PROV-DM** ([R10]): Structures entity–activity–agent lineage from textual passage to profile parameter to immutable execution run.
- **GUM / NIST TN 1297** (JCGM 100:2008 [R11]): Propagates justified continuous input/parameter uncertainty via root implicit differentiation without treating discrete cultural conventions as probability distributions.
- **Shapley / Counterfactual Attribution** (Lundberg & Lee, 2017 [R12]): Motivates additive attribution over orderings, but unconstrained Shapley substitution creates historically impossible hybrids; this motivates our compatibility-constrained profile graph $G=(V,E)$.

## 6. Refined Novelty Hypothesis

Systematic OpenAlex (`S01`–`S06`) and Crossref (`S07`–`S08`) searches confirm that no existing work unifies all seven components of our gap matrix (`research/novelty_audit/prior_art_matrix.csv`) in one quantitatively evaluated, MIT-clean, reproducible benchmark framework.
