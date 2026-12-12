"""Status boundaries of attribute() that three mutants of the first fresh cohort slipped through."""
import numpy as np

from beyond_panchanga.attribution.identified_set import attribute

FACTORS = {"a": ["0", "1"], "b": ["0", "1", "2"]}
REF = {"a": "0", "b": "0"}


def mask(*cells):
    out = np.zeros((2, 3), bool)
    for c in cells:
        out[c] = True
    return out


def test_status_separates_joint_partial_and_no_identification():
    full_block = attribute(mask((0, 0), (0, 1), (1, 0), (1, 1)), FACTORS, REF)  # b is 0 or 1 whatever a is
    assert (full_block.status, full_block.identified) == ("not_identified", {})
    joint = attribute(mask((0, 0), (0, 1), (1, 0)), FACTORS, REF)
    assert joint.status == "jointly_identified"
    partial = attribute(mask((1, 0), (1, 2)), FACTORS, REF)
    assert (partial.status, partial.identified, partial.undetermined) == ("partially_identified", {"a": "1"}, {"b": ["0", "2"]})


def test_one_survivor_is_an_identification_and_only_zero_is_empty():
    one = attribute(mask((1, 2)), FACTORS, REF)
    assert (one.status, one.n_consistent, one.identified) == ("identified", 1, {"a": "1", "b": "2"})
    empty = attribute(mask(), FACTORS, REF)
    assert (empty.status, empty.n_consistent) == ("no_admissible_explanation", 0)
