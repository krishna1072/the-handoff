# Decision log

A person fills this in. Agents cannot write to this file (a hook blocks it).
Agents write proposals in `decisions/proposals/`. You read the proposal, decide, and
record the call here. If the call changes a value, edit `config.yaml` by hand too and set its status to `approved`.

## The calls

| ID | Call | Owner | Options an agent may bring | Decided value | Decided by | Date | Why | Proposal file |
|---|---|---|---|---|---|---|---|---|
| D1 | Target category | person | Top categories by reach: `python -m handoff.run categories` | FROZEN PIZZA | Krishna Akurathi (repo owner) | 2026-12-15 | 26.9% of the 2,419 test households bought frozen pizza in the 28 days after the cutoff (run 20261215-200915-02ddf0). That gives enough buyers and non-buyers. It's an occasional buy, so the model has to beat the "bought it before" rule. Staples sit at 46–53% (milk 52.7%, bread 50.1%, soft drinks 46.0%) and are mostly habit. | none |
| D2 | Horizon (days after the cutoff that count as a buy) | person | 14, 28, 42 | 28 | Krishna Akurathi (repo owner) | 2026-12-15 | The question is the next 4 weeks. The label window (Oct 1–28, 2017) fits inside the data, and the last trip is 2017-12-31 on the store's local clock. | none |
| D3 | Cutoff date (features use data before it, the label uses data after it) | person | Any date that leaves the full horizon inside the data | 2017-10-01 | Krishna Akurathi (repo owner) | 2026-12-15 | Leaves nine months of history before the cutoff and room for a training cutoff 4 weeks earlier. It also keeps the label window clear of Thanksgiving and the December holidays. | none |
| D4 | How to treat new households (too little history) | person | `exclude_and_report`, `include_flagged` | exclude_and_report | Krishna Akurathi (repo owner) | 2026-12-15 | 27 households have too little history to score fairly. Set them aside, but list them in the label report so nobody is dropped silently. | none |
| D5 | Minimum history weeks | agent recommends, person approves | 4, 8, 12 | 8 | Krishna Akurathi (repo owner) | 2026-12-15 | Eight weeks gives every scored household at least two 4-week windows of history. It sets aside 27 of 2,446 households. | none |
| D6 | Features allowed in the model | agent recommends, person approves | `all`, or a named list | the original 14 (not trip_gap_std, not cat_coupon_disc_12w) | Krishna Akurathi (repo owner) | 2026-12-15 | Neither new input helped on the test weeks: trip_gap_std lowered AUC 0.795 to 0.789, and the coupon input's gain was within noise (runs 20261215-201036-5ae63c, 20261216-044037-5ae63c). The coupon input also records who was already sent coupons, so an offer model would learn to pick the people we already picked. | 001-trip-gap-std.md, 002-cat-coupon-disc-12w.md |
| D7 | Cut-off for who gets the offer (top share of scores) | person | Top 5, 10, 20 percent | 0.10 (top 10 percent) | Krishna Akurathi (repo owner) | 2026-12-16 | Reaches 242 test households; 166 bought (69%), vs 129 buyers for the simple rule at the same cut-off (run 20261216-164246-e037ce). A first test, not final: the model predicts who will buy, not who the offer will change, so many of these would buy anyway. Start small and measure before widening. | none |
| D8 | Is the model good enough to use? | person | Evidence from the eval agent | Not yet. Good enough for a controlled test only | Krishna Akurathi (repo owner) | 2026-12-18 | Run 20261216-164246-e037ce: AUC 0.795 vs 0.678 for the rule, and 166 buyers in the model's top 242. But it finds people who buy anyway, not people the offer changes. Before full use: pick households we can influence, hold back half from the offer, and follow both groups over time (repeat buys, and buying later without an offer). Also check a second window clear of holidays, settle the rule tie-break (129 vs 124 buyers) and fix the score stage so it cannot overwrite a frozen run. Stop if the offered group does not buy clearly more than the held-out group. | none |
## Notes

Write anything else a future reader should know. For example, what you would change next time.

- 2026-12-15: D2–D5 began as repo defaults. I reviewed and signed them. D6 and D7 wait for Part 3. D8 is open.
- 2026-12-15: D6 signed. The agents recommended dropping both new inputs on the score alone. The targeting reason is mine.
- 2026-12-16: D7 signed as a first test. The agent raised on its own that the model predicts who will buy, not who the offer will change. I agree, so I start at 10 percent and measure.
- 2026-12-18: D8 decided: not yet, controlled test only. Idea to follow up: target households the offer can influence and track them over time, to separate a real habit from a paid-for purchase.
