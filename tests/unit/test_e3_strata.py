import pandas as pd

from scripts.analyze_e3_strata import summarize_stratum


def test_paired_comparison_distinguishes_defects_and_legitimate_variation():
    cases = pd.DataFrame({
        "example_only_flagged": [0, 0, 1],
        "hybrid_full_flagged": [1, 1, 1],
    })
    defects = summarize_stratum(cases, positive=True)
    assert (defects["hybrid_only_correct"], defects["example_only_correct"]) == (2, 0)
    assert defects["exact_mcnemar_two_sided_p"] == 0.5
    legitimate = summarize_stratum(cases, positive=False)
    assert (legitimate["hybrid_only_correct"], legitimate["example_only_correct"]) == (0, 2)
    assert legitimate["exact_mcnemar_two_sided_p"] == 0.5
