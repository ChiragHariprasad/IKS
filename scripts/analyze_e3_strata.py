"""Stratify the original E3 paired comparison by known case class."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd
from scipy.stats import binomtest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "results/raw/EXP-E3-FAULT-INJECTION/events.parquet"
DESTINATION = ROOT / "results/processed/e3_stratified_mcnemar.json"


def summarize_stratum(frame: pd.DataFrame, positive: bool) -> dict:
    expected = int(positive)
    example_correct = frame["example_only_flagged"] == expected
    hybrid_correct = frame["hybrid_full_flagged"] == expected
    hybrid_only = int((hybrid_correct & ~example_correct).sum())
    example_only = int((example_correct & ~hybrid_correct).sum())
    discordant = hybrid_only + example_only
    return {
        "n": len(frame),
        "example_correct": int(example_correct.sum()),
        "hybrid_correct": int(hybrid_correct.sum()),
        "hybrid_only_correct": hybrid_only,
        "example_only_correct": example_only,
        "exact_mcnemar_two_sided_p": float(binomtest(hybrid_only, discordant, 0.5).pvalue) if discordant else 1.0,
    }


def main() -> None:
    df = pd.read_parquet(SOURCE)
    detectable = df[(df["kind"] == "seeded_defect") & (df["is_equivalent_mutant"] == 0)]
    legitimate = df[df["kind"] == "legitimate_variation"]
    result = {
        "source": SOURCE.relative_to(ROOT).as_posix(),
        "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "limitations": "Exploratory unadjusted paired tests; fault types repeat across profiles and cases are author-constructed.",
        "detectable_defects": summarize_stratum(detectable, True),
        "legitimate_variations": summarize_stratum(legitimate, False),
    }
    DESTINATION.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(DESTINATION)


if __name__ == "__main__":
    main()
