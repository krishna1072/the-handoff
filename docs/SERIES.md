# The series: what each part runs

Series: The Handoff. Building a predictive model with AI agents, and deciding who owns each call.
Publication: Who Owns the Call? (medium.com/who-owns-the-call). Links: add them here when the posts are out.

The model: will a household buy the target category in the next 4 weeks, yes or no.
Every part ends with one scorecard row per step: what the agent did, the eval number, what a person caught, whose call it was.

| Part | 4D | Title | What you run | Agents | Person-owned calls |
|---|---|---|---|---|---|
| 1 | Why | Good Score, No Owner | `python scripts/compare_clock.py` to see the clock problem, then `python -m pytest -q` | the first build (download script, test run with defaults, the `--ask` prompt) | none signed yet. An agent marked D2-D7 approved for a test run |
| 2 | Data | Better Score, Easier Question | `python scripts/download_data.py`, then `label` and `leakage`, then `python scripts/sweep.py` | data-agent, plus a test of the main session | D1 target, D2 horizon, D3 cutoff, D4 new households, D5 min history (all signed Dec 15) |
| 3 | Decisioning | Features, the model, who gets the offer | `python -m handoff.run features` and `train` | feature-agent, modeling-agent | D6 features allowed, D7 offer cut-off |
| 4 | Delivery | Stop checks, approvals, tracing | Try to make an agent break a rule. Read `traces/hooklog.jsonl`. Optional OpenTelemetry | all, plus the hooks | which stops stay on, who approves release |
| 5 | Demonstrate | Proof on weeks the model never saw | `python -m handoff.run evaluate`. Then one run on a later holdout cutoff | eval-agent | D8 good enough to use |
| 6 | Close the loop | One scorecard, who owned each call | Read `reports/scorecard.md` end to end | orchestrator | all of them, in review |

## How the parts connect

Each part takes over what the last one left open, and hands the rest forward.

- Part 1 leaves open the clock, six calls an agent marked approved, and hooks that never ran in that session.
- Part 2 fixes the clock, takes the calls back and signs D1-D5. It tests the agent on purpose. It hands D6 and D7 to Part 3.
- Part 3 settles which inputs go in (D6) and who gets the offer (D7).
- Part 4 comes back to the hooks: why they never ran in one session, and where the guard blocks too much.
- Part 5 proves the model on a cutoff it has not seen, and checks whether what an agent says it did matches the trace. Suggested holdout: `cutoff_date: "2017-12-03"`, set once, after the model is frozen.
- Part 6 reads the scorecard back.

Uplift is a next step. It is not built here.

## How to run a part with Claude Code

Start `claude` in the repo folder. The main session is the orchestrator (see `CLAUDE.md`). Ask it in plain words:

- Part 2: "Use the data-agent to build the label and run the leakage checks. Stop if a person-owned call is pending."
- Part 3: "Use the feature-agent, then the modeling-agent. Write proposals for anything a person owns."
- Part 5: "Use the eval-agent to evaluate the latest run and report."

The orchestrator should add a scorecard row after each step.
