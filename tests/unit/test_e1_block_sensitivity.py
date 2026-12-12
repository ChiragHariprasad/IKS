import numpy as np
import pytest

from scripts.analyze_e1_dependence import block_bootstrap_mae


def test_constant_and_missing_days_preserve_mae():
    result = block_bootstrap_mae(np.array([2.0, np.nan, -2.0, 2.0]), 2, draws=200)
    assert result["n_observations"] == 3
    assert result["mae_s"] == 2.0
    assert result["ci95_s"] == [2.0, 2.0]


def test_dependent_blocks_change_interval_and_are_reproducible():
    values = np.repeat([1.0, 9.0, 1.0, 9.0], 25)
    short = block_bootstrap_mae(values, 1, draws=1000)
    long = block_bootstrap_mae(values, 25, draws=1000)
    assert long == block_bootstrap_mae(values, 25, draws=1000)
    assert long["ci95_s"][1] - long["ci95_s"][0] > short["ci95_s"][1] - short["ci95_s"][0]


def test_invalid_block_length_is_rejected():
    with pytest.raises(ValueError):
        block_bootstrap_mae(np.ones(3), 4)
