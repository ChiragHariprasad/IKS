# Review packet for an independent specialist

**Status: prepared, not yet reviewed.** No judgement in this folder comes from a reviewer, and the paper must not report one until the form has been returned.

## What is asked
`review_form.csv` lists every field of the classical profiles with the value encoded, its wording and its source. For each item please state whether the source supports the value, which value you would read, and which status you would give it (documented, inferred, disputed, unresolved). Items without published corroboration come first; they need a specialist most.

## Who can review
Two people who read astronomical Sanskrit, neither involved in the software, working separately. A third settles disagreements.

## Material
- Passages used: `research/source_register/source_passages/`
- Readings already confirmed by published scholarship: `research/source_register/interpretation_reviews/scholarly_corroboration.csv`
- Numerical checks: `results/processed/e1_arya_external.json`, `e1_pancanga.json`, `e1_classical_validation.json`

Please fill in the form before looking at the numerical checks.

## Questions that the numbers cannot settle
1. Is 24-entry tabular interpolation in both directions a fair rendering of the procedure in *Surya-siddhanta* II.31-33?
2. The *Khandakhadyaka* gives the solar apogee as 80 degrees and its supplement 77. Is it right to treat these as two systems rather than one corrected value?
3. The profiles leave out the corrections for the equation of time, the length of daylight and later bija. For which uses is that acceptable?
4. Are the three cross-school combinations marked *undocumented* in `data/profiles/compatibility_graph.yaml` attested anywhere?

## Reporting
Percentage agreement and Cohen's kappa between the two reviewers before discussion, every disagreement, and how it was settled.
