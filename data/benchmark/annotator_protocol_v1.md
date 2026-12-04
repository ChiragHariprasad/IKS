# Independent Source-Grounding & Discrepancy Annotator Protocol (v1.0)

> **Status note (F09.1 transparency):** This protocol defines the blinding rules, sampling frame, coding rubric, and inter-annotator agreement (`Cohen's kappa`) analysis required for external validation by independent domain scholars prior to archival revision. Because multi-annotator independent coding has not yet been executed in this release, no fabricated human-annotator statistics are reported in the manuscript.

## 1. Objective
Evaluate attribution completeness and false-hybrid rejection against ground-truth labels derived **independently** of any automated output (`B0`–`B5`), separating genuine multi-factor interactions from graph-encoded single-factor edges.

## 2. Annotator Eligibility & Blinding
- **Panel:** Minimum $m = 2$ independent annotators with graduate-level competence in *jyotiṣa* / computational calendrics, plus a tie-break adjudicator not involved in software implementation.
- **Materials Supplied:**
  1. Primary Sanskrit passages + translations (`research/source_register/source_passages/`).
  2. Date, station coordinates, sunrise timestamps, and raw civil-day outputs for Profile A and Profile B (`date`, `sunrise`, `tithi`, `pakṣa`, `month`, `tithi_end`).
- **Materials Withheld (Strict Blinding):**
  - Compatibility graph edges `G = (V, E)`, automated `B0`–`B5` predictions, and author-assigned cluster tags.

## 3. Coding Rubric (Per Discrepancy Case)
For each sampled discrepancy pair $(A, B, t, \ell)$:
1. **Identifiability Verdict:** `identifiable` vs. `non_identifiable_cross_bundle` vs. `unresolved_source_incomplete`.
2. **Primary Causal Factor Group(s):** Multi-label subset of `{M, EK, C, A, T, L, R, D, N}` with primary-text or astronomical justification.
3. **Admissible Counterfactual Ordering:** Whether intermediate hybrid configurations between $A$ and $B$ respect coupled parameter bundles (e.g., forbidding Siddhāntic apogee swapping into DE440s).

## 4. Planned Statistical Agreement Metrics
Compute before adjudication:
- Unweighted & weighted Cohen's $\kappa$ on `Identifiability Verdict` and per-factor-group presence (`macro-kappa`), with 95% bootstrap/analytical confidence intervals.
- Selective attribution matrix (`correct`, `incorrect`, `abstain`, `invalid_hybrid`) comparing automated `B4`/`B5` predictions against adjudicated independent labels.
