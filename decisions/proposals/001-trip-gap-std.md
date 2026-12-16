# Proposal 001: keep or drop trip_gap_std

- Decision ID (from decision_log.md): D6
- Proposed by (agent): feature-agent (built it), eval-agent (measured it); written by the orchestrator
- Run id (where the evidence comes from): 20261215-201036-5ae63c (15 features), compared with 20261215-200915-02ddf0 (14 features)
- Date: 2026-12-15

## The call
Should the new feature `trip_gap_std` be in the allowed feature list?

## Options
1. Drop it. Keep the 14 features that run 20261215-200915-02ddf0 used.
2. Keep it. Allow all 15 features.

## Evidence
- What it is: the standard deviation of days between shopping dates, using all history before the cutoff. Blank if a household has fewer than 3 shopping dates.
- How it was picked: six candidates were compared on pre-cutoff data only. Fit on labels at cutoff 2017-07-09, validated at 2017-08-06, 5 seeds. `trip_gap_std` had the best AUC gain, +0.0037, and its PR-AUC change was -0.0002. Every candidate moved AUC by less than 0.005. Source: `tests/validate_candidates.py` console output (no run_id).
- Leakage: 5/5 checks passed in 20261215-201036-5ae63c.
- Test set (`metrics.json` in each run, 2,419 households):

| Metric | 14 features | 15 features | Change |
|---|---|---|---|
| AUC | 0.795 | 0.789 | -0.006 |
| PR-AUC | 0.603 | 0.589 | -0.014 |
| Brier (lower is better) | 0.155 | 0.157 | +0.002 |
| Capture, top 10% (draft D7) | 0.255 | 0.260 | +0.005 |

- Paired bootstrap from the eval-agent (2,000 resamples, console output only). AUC change -0.006, 95% CI -0.012 to -0.001. Capture change +0.004, 95% CI -0.009 to +0.015.

## Recommendation
Drop it (option 1). It made AUC slightly worse on the test set, and the change in capture is within noise. None of the other five candidates looked better on validation.

## What happens if nobody decides
Runs keep using `all`, so `trip_gap_std` stays in the model. To drop it, code has to change. Either remove it from `src/handoff/features.py` or add a named feature list to `features_allowed`.
