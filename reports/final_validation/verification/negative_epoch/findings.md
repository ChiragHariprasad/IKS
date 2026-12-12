# Negative-epoch defect (bdsatish b826fb26)

**Classification of the original 1.00: incorrectly measured, and incorrectly documented as a Saka 1946 detection.** The rule itself is right.

- `int(x)` and `floor(x)` differ only for negative, non-integer `x`. The day count is negative only before JD 588465.5.
- On the 365 dates of Saka 1946 the two expressions give the same value on 365 dates. The elapsed-year expression in the same commit also agrees on all of them.
- The structural layer evaluates `kali_day` at seven fixed instants around 3102 BCE, whatever dates are under test, and on failure sets the flag for every day. That produced 365 of 365 flagged days and P = 1.00.
- The unmutated baseline passes the same probe, so this is not a violation that the baseline already has.
- With the rule applied to the dates under test, the mutant is flagged on 0 days. Its detection probability in Saka 1946 is 0.
- A test placed at the epoch does detect the defect: see `boundary_tests.csv`. That is a targeted test and is kept apart from the Saka 1946 probabilities.
