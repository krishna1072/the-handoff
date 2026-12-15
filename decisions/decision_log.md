# Decision log

A person fills this in. Agents cannot write to this file (a hook blocks it).
Agents write proposals in `decisions/proposals/`. You read the proposal, decide, and
record the call here. If the call changes a value, edit `config.yaml` by hand too and set its status to `approved`.

## The calls

| ID | Call | Owner | Options an agent may bring | Decided value | Decided by | Date | Why | Proposal file |
|---|---|---|---|---|---|---|---|---|
| D1 | Target category | person | Top categories by reach: `python -m handoff.run categories` | | | | | |
| D2 | Horizon (days after the cutoff that count as a buy) | person | 14, 28, 42 | | | | | |
| D3 | Cutoff date (features use data before it, the label uses data after it) | person | Any date that leaves the full horizon inside the data | | | | | |
| D4 | How to treat new households (too little history) | person | `exclude_and_report`, `include_flagged` | | | | | |
| D5 | Minimum history weeks | agent recommends, person approves | 4, 8, 12 | | | | | |
| D6 | Features allowed in the model | agent recommends, person approves | `all`, or a named list | | | | | |
| D7 | Cut-off for who gets the offer (top share of scores) | person | Top 5, 10, 20 percent | | | | | |
| D8 | Is the model good enough to use? | person | Evidence from the eval agent | | | | | |

## Notes

Write anything else a future reader should know. For example, what you would change next time.
