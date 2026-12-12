# Research Questions (revised 2026-12-12)

The paper asks three questions. The six earlier questions and hypotheses are kept below as a record.

- **RQ1 (Reconstruction):** Do executable profiles of historical and modern conventions reproduce results that were computed independently of this project?
- **RQ2 (Verification):** Which kinds of check expose real defects in calendar software, and does aligning conventions first prevent legitimate variation from being reported as a defect?
- **RQ3 (Attribution):** Under what conditions do the printed outputs of a program determine the conventions it used, and can a method recognize when they do not?

Uncertainty, portability and extension are supporting analyses.

# Earlier version

# Research Questions and Testable Hypotheses

## Research Questions

- **RQ1 (Specification):** Can distinct source-documented Indian calendrical profiles be represented in one schema without flattening their assumptions, source interpretations, or calendrical conventions?
- **RQ2 (Reconstruction and Verification):** Can a hybrid source-derived, property-based, metamorphic, and differential test suite detect meaningful implementation faults in the selected calculations without misclassifying documented convention differences as defects?
- **RQ3 (Discrepancy Attribution):** Can admissible profile transitions explain which documented factor groups account for numerical event-time and calendar-label divergences, including interactions and non-identifiable cases?
- **RQ4 (Uncertainty and Sensitivity):** How do numerical solver tolerance, location/time precision, and source-supported parameter ranges affect event time and label stability near angular boundaries?
- **RQ5 (Reproducibility):** Can benchmark outputs be regenerated deterministically within declared numerical tolerances from versioned profile evidence, software, ephemeris, data, input, and experiment configuration?
- **RQ6 (Extensibility):** Can an additional source-backed profile be added primarily through declarative configuration and modular strategies, with measurable low core-code changes?

## Testable Hypotheses (Evaluated Experimentally in E1–E7)

- **H1:** Explicit configuration alignment reduces false mismatch/defect reports compared with naïve label comparison.
- **H2:** Combined source-derived, property-based, and metamorphic testing detects injected implementation faults missed by example-only tests.
- **H3:** Compatibility-constrained graph/path attribution identifies planted, source-valid factor changes with lower false historical hybrid attribution than unconstrained substitution or one-factor-at-a-time baselines.
- **H4:** Calendar-element labels exhibit higher scenario instability near relevant angular boundaries ($m(t) \to 0^\circ$) than in boundary-distant strata.
- **H5:** Adding a third source-backed profile (*Ārdharātrika-pakṣa* / *Brāhma-pakṣa* candidate) reuses the generic event, verification, attribution, and uncertainty infrastructure with low core-code modification.
- **H6:** Immutable run snapshots and pinned environments permit reproducible regeneration of benchmark outputs within declared numerical tolerances.
