# Proposal 002: allow cat_coupon_disc_12w or not

- Decision ID (from decision_log.md): D6
- Proposed by (agent): feature-agent (built it), eval-agent (measured it); written by the orchestrator
- Run id (where the evidence comes from): 20261216-044037-5ae63c (16 features), compared with 20261215-201036-5ae63c (15) and 20261215-200915-02ddf0 (14)
- Date: 2026-12-15

## The call
Should the new feature `cat_coupon_disc_12w` be in the allowed feature list?

## Options
1. Do not allow it.
2. Allow it.

## Evidence
- What it is: the sum of `coupon_disc` + `coupon_match_disc` on FROZEN PIZZA rows with quantity > 0, dated in [cutoff - 84 days, cutoff). In dollars; 0 if none. Store markdowns (`retail_disc`) are not included.
- Leakage: 5/5 checks passed in 20261216-044037-5ae63c. A test plants coupon rows dated on the cutoff and shows they change nothing. The data has no campaign tables, so campaign timing cannot be checked. The feature uses only discounts on pre-cutoff rows.
- Sparse: 81 of 2,419 test households have a non-zero value. Correlation with the label is 0.039 on the test set and 0.072 on the train set (feature-agent, read-only calculation).
- Test set (`metrics.json` in each run, 2,419 households):

| Metric | 14 features | 15 features | 16 features |
|---|---|---|---|
| AUC | 0.795 | 0.789 | 0.791 |
| PR-AUC | 0.603 | 0.589 | 0.592 |
| Brier (lower is better) | 0.155 | 0.157 | 0.157 |
| Capture, top 10% (draft D7) | 0.255 | 0.260 | 0.264 |

- Paired bootstrap from the eval-agent (2,000 resamples, console output only):
  - AUC, 16 minus 15: +0.002, 95% CI -0.003 to +0.007
  - AUC, 16 minus 14: -0.004, 95% CI -0.009 to +0.000
  - Capture, 16 minus 15: +0.003, 95% CI -0.009 to +0.014
  - Capture, 16 minus 14: +0.007, 95% CI -0.006 to +0.019

## Recommendation
Do not allow it (option 1). It is leak-clean, but its gain is within noise. The 14-feature model is as good or better on AUC, PR-AUC and Brier. This also fits proposal 001, which recommends dropping `trip_gap_std`.

## What happens if nobody decides
Runs keep using `all`, so the feature stays in the model. To remove it, code has to change. Either drop it from `src/handoff/features.py` or set a named list in `features_allowed`.
