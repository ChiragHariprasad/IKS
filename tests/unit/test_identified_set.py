"""The identified set must be sound: a factor it reports is never wrong when the truth is in the space."""
import numpy as np
import pytest

from beyond_panchanga.attribution.identified_set import attribute

FACTORS = {"a": ["0", "1"], "b": ["0", "1", "2"]}
REF = {"a": "0", "b": "0"}


def consistent(y, tau):
    a, b = np.meshgrid([0, 1], [0, 1, 2], indexing="ij")
    return np.all([abs(obs - f) <= tau for obs, f in zip(y, (10 * a + b, a + b))], axis=0)


def test_unique_joint_and_empty_sets():
    got = attribute(consistent((12, 3), 0.4), FACTORS, REF)
    assert (got.status, got.identified, got.changed_factors) == ("identified", {"a": "1", "b": "2"}, ["a", "b"])
    trade_off = np.array([[False, True, False], [True, False, False]])  # only a + b = 1 is known
    assert attribute(trade_off, FACTORS, REF).status == "jointly_identified"
    assert attribute(np.zeros((2, 3), bool), FACTORS, REF).status == "no_admissible_explanation"
    assert attribute(np.ones((2, 3), bool), FACTORS, REF).identified == {}
    with pytest.raises(ValueError):
        attribute(np.ones((3, 2), bool), FACTORS, REF)


def test_reported_factors_are_never_wrong_within_bounds():
    rng = np.random.default_rng(0)
    for _ in range(500):
        a, b, tau = int(rng.integers(2)), int(rng.integers(3)), rng.uniform(0.1, 6)
        y = (10 * a + b + rng.uniform(-tau, tau), a + b + rng.uniform(-tau, tau))
        got = attribute(consistent(y, tau), FACTORS, REF)
        assert got.n_consistent >= 1
        assert all({"a": str(a), "b": str(b)}[k] == v for k, v in got.identified.items())
