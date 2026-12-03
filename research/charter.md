# Research Charter: Beyond Panchanga Calculation

**Working Title:** A Variant-Aware, Source-Grounded Framework for Reproducible Reconstruction and Verification of Indian Lunisolar Calendars: Provenance, Uncertainty Quantification, and Discrepancy Attribution

**Alternative Presentation / Product Framing:** *Beyond Panchanga Calculation*

**Target Publication Venue:** *IEEE Access* (Research Article, pending novelty audit and empirical experiment outcomes; publication is a target, not a guaranteed outcome).

---

## 1. Core Research Question

Can a source-grounded computational framework reconstruct selected Indian lunisolar calendar profiles, verify their implementations, distinguish software faults from legitimate astronomical-model and calendrical-convention differences, attribute observed discrepancies to documented profile factors, and quantify numerical/input sensitivity without conflating discrete traditional variation with statistical uncertainty?

## 2. Conceptual Separation (Three Independent Dimensions)

Every layer of the codebase, schema, persistence layer, benchmark suite, UI, and manuscript strictly separates:

1. **Astronomical Model ($M, E, K, \ldots$):** How solar and lunar longitudes, anomalies, and horizon phenomena are computed (e.g., classical *Siddhāntic* mean/manda-epicycle models vs. modern numerical ephemeris JPL DE440).
2. **Calendrical Convention ($C, D, R, A, \ldots$):** How positions and astronomical event instants map into civil day assignments (`sunrise` vs. `midnight`), lunar month boundaries (`amānta` vs. `pūrṇimānta`), intercalary/omitted month rules, and sidereal/karaṇa lookup sequences.
3. **Software Engine ($e$):** Which executable implementation runs a declarative profile specification (`siddhanta_exact`, `skyfield_de440s`, `astronomy_engine_vsop`, or audited external comparators), exposing an explicit capability matrix for supported, unsupported, and unknown configuration fields.

## 3. Mandatory Integrity Rules & Scope Decisions

- **Rule 1 (No Silent Completion):** Candidate historical profiles (*Ārya-pakṣa*, *Saura-pakṣa*, *Ārdharātrika-pakṣa*) may not be marked `complete` unless every required field is backed by a verified primary/critical source passage or explicitly recorded as `unresolved` / `disputed`.
- **Rule 2 (Versioned Scope Decision — Strict Primary Texts vs. Commentary Augmentation):**
  - During the source audit (Phase 2), primary inspection of *Āryabhaṭīya* (Clark 1930; Shukla & Sarma 1976) verified exact revolution counts, `mahāyuga` civil days (`1,577,917,500`), sunrise Laṅkā epoch, Sun's *mandocca* (`78°`), and constant *manda* epicycles (`13.5°` Sun, `31.5°` Moon). However, *Āryabhaṭīya* itself does not prescribe the 27-Yoga enumeration, the 60-slot Karaṇa sequence, or regional *amānta/pūrṇimānta* month-naming rules. Those fields are explicitly marked `unresolved` in the strict profile (`arya_paksa_strict_v1`) and explicitly isolated when comparing against commentary/Siddhānta-augmented profiles.
  - Primary inspection of *Sūrya-siddhānta* (Burgess 1860 recension, Ch. 1, 2, 14) verified `1,577,917,828` civil days, midnight calculation epoch (`laṅkāyāṃ ārdharātrikaḥ`, SS 1.50), sunrise civil day reckoning (SS 1.36), pulsating *manda* epicycles (`14°/13°40'` Sun, `32°/31°40'` Moon, SS 2.34 & 2.38), Sun's *mandocca* (`387` revs/kalpa -> `77°07'48"` at Kaliyuga start per SS 1.41 & 1.45–47; competing readings noted), Tithi (`720'`), Nakṣatra (`800'`), Yoga (`800'`), Karaṇa (`SS 2.67–69` 4 fixed + 7×8 movable), and full-moon month naming (`SS 14.15–17`).
  - Therefore, first-paper historical claims are bounded to **selected astronomical calculation and Panchanga-element profiles** with explicit `unresolved` flags where primary texts omit downstream regional ritual or month-naming conventions.
- **Rule 3 (License Isolation):** Public GPL/AGPL repositories (`VedicDateTime` GPL>=3 using `swephR`, `webresh/drik-panchanga` AGPL using `pyswisseph`, `surendrajat/panchang` AGPL using `astronomy-engine`, `jyotisham/jyotisha` MIT wrapper importing AGPL `pyswisseph`) are audited as external comparators and documentation witnesses only. Zero GPL/AGPL or Swiss Ephemeris code is copied into `src/beyond_panchanga/`.
- **Rule 4 (No Modern Ground-Truth Myth):** JPL DE440 (`de440s.bsp`) is a pinned contemporary astronomical reference (`2000–2030` window), and IMD *Rashtriya Panchang* (`Saka 1948 / 2026–27 A.D.`, PAC Kolkata) is an edition- and station-bound contemporary conformance reference (`82°30'E, 23°11'N`, upper-limb `31' + 16' = 47'` sunrise, Lahiri ayanāṃśa `24°13'30"` on 1 Chaitra 1948 SE). Neither is treated as historical truth for ancient Siddhāntic traditions.
- **Rule 5 (No Conflation of Discrete Variation and Random Uncertainty):** Discrete cultural/model conventions are modeled as scenarios or admissible profile transitions, never as statistical noise or probability distributions.
- **Rule 6 (No Unconstrained Hybrid Attribution):** Counterfactual attribution operates strictly over the admissible profile compatibility graph $G=(V,E)$ (`\mathcal{A}(p)`), reporting joint/compound transitions or `not_identifiable` / `unresolved` whenever no source-valid intermediate profile exists.
- **Rule 7 (Reproducible Evidence Chain):** Every reported figure, table, UI value, and manuscript claim links directly to an immutable run manifest, pinned data/profile hashes, and committed analysis script.
