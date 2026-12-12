"""Set-identified attribution: which configuration factors do the observed outputs actually determine?

Observations y_i = f_i(x*) + e_i come with known bounds |e_i| <= tau_i (almanac rounding plus model tolerance).
The identified set I(y) holds every configuration x in the declared space with |y_i - f_i(x)| <= tau_i for all i.

* x* in the space implies x* in I(y), so a factor that is constant over I(y) equals the true factor.
* If a factor takes two values in I(y), the outputs alone cannot decide it: both values explain y within bounds.
* I(y) empty means the true configuration is outside the declared space, or a bound is wrong.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Attribution:
    status: str  # "identified", "jointly_identified", "partially_identified", "not_identified", "no_admissible_explanation"
    identified: dict[str, str]
    undetermined: dict[str, list[str]]
    changed_factors: list[str]  # identified factors whose value differs from the reference configuration
    n_consistent: int


def attribute(consistent: np.ndarray, factors: dict[str, list[str]], reference: dict[str, str]) -> Attribution:
    """`consistent` is a boolean array with one axis per factor, in the order of `factors`."""
    if consistent.shape != tuple(len(v) for v in factors.values()):
        raise ValueError(f"consistency array {consistent.shape} does not match the factor space")
    count = int(consistent.sum())
    if count == 0:
        return Attribution("no_admissible_explanation", {}, {}, [], 0)
    identified, undetermined = {}, {}
    for axis, (name, values) in enumerate(factors.items()):
        seen = consistent.any(axis=tuple(a for a in range(consistent.ndim) if a != axis))
        left = [v for v, s in zip(values, seen) if s]
        if len(left) == 1:
            identified[name] = left[0]
        else:
            undetermined[name] = left
    if not undetermined:
        status = "identified"
    elif count < np.prod([len(v) for v in undetermined.values()]):
        status = "jointly_identified"  # the open factors constrain each other
    else:
        status = "partially_identified" if identified else "not_identified"
    changed = [k for k, v in identified.items() if v != reference[k]]
    return Attribution(status, identified, undetermined, changed, count)
