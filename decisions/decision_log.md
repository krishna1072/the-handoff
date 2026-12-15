# Decision log

A person fills this in. Agents cannot write to this file (a hook blocks it).
Agents write proposals in `decisions/proposals/`. You read the proposal, decide, and
record the call here. If the call changes a value, edit `config.yaml` by hand too and set its status to `approved`.

## The calls

| ID | Call | Owner | Options an agent may bring | Decided value | Decided by | Date | Why | Proposal file |
|---|---|---|---|---|---|---|---|---|
| D1 | Target category | person | Top categories by reach: `python -m handoff.run categories` | FROZEN PIZZA | Repo owner, accepting Claude's recommendation | 2026-12-15 | About 1 in 4 households (26.7%) buy it in the 28 days after the cutoff. Enough buyers and non-buyers, and an occasional buy, so the model has to beat the past-purchase rule. Staples (milk, bread, soft drinks) sit at 45-53% and are mostly habit | none |
| D2 | Horizon (days after the cutoff that count as a buy) | person | 14, 28, 42 | 28 | Claude, under authority the repo owner delegated for testing | 2026-12-15 | Repo default and the 4-week question the model answers. Fits inside the data (ends 2018-01-01) | none |
| D3 | Cutoff date (features use data before it, the label uses data after it) | person | Any date that leaves the full horizon inside the data | 2017-10-01 | Claude, under authority the repo owner delegated for testing | 2026-12-15 | Repo default. Nine months of history before it, and the 28-day label window plus the earlier train cutoff fit inside the data | none |
| D4 | How to treat new households (too little history) | person | `exclude_and_report`, `include_flagged` | exclude_and_report | Claude, under authority the repo owner delegated for testing | 2026-12-15 | Repo default. Only 27 households are affected in the draft run, and they are listed in the label report, not hidden | none |
| D5 | Minimum history weeks | agent recommends, person approves | 4, 8, 12 | 8 | Claude, under authority the repo owner delegated for testing | 2026-12-15 | Repo default. Sets aside 27 of about 2,446 households | none |
| D6 | Features allowed in the model | agent recommends, person approves | `all`, or a named list | all | Claude, under authority the repo owner delegated for testing | 2026-12-15 | All 14 features passed the 5 leakage checks in the draft run | none |
| D7 | Cut-off for who gets the offer (top share of scores) | person | Top 5, 10, 20 percent | 0.10 | Claude, under authority the repo owner delegated for testing | 2026-12-15 | Repo default. Test value only, not an offer decision | none |
| D8 | Is the model good enough to use? | person | Evidence from the eval agent | | | | | |

## Notes

Write anything else a future reader should know. For example, what you would change next time.

- 2026-12-15: D1 was chosen by the repo owner. D2-D7 are test settings. Claude set them under authority the owner delegated for testing the code, not real person-owned calls. Review them before any write-up or release. D8 is left open on purpose.
