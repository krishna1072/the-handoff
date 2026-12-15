# The series: what each part runs

Series: The Handoff. Building a predictive model with AI agents, and deciding who owns each call.
Publication: Who Owns the Call? (medium.com/who-owns-the-call). Links: add them here when the posts are out.

The model: will a household buy the target category in the next 4 weeks, yes or no.
Every part ends with one scorecard row per step: what the agent did, the eval number, what a person caught, whose call it was.

| Part | 4D | Title | What you run | Agents | Person-owned calls |
|---|---|---|---|---|---|
| 1 | Why | Good Score, No Owner | `python -m pytest -q`, then `python -m handoff.scorecard --help` to see the scorecard columns | none | none yet. The rules of the build |
| 2 | Data | The label and the leakage check | `python scripts/download_data.py`, `python -m handoff.run categories`, then `label` and `leakage` | data-agent | D1 target, D2 horizon, D3 cutoff, D4 new households |
| 3 | Decisioning | Features, the model, who gets the offer | `python -m handoff.run features` and `train` | feature-agent, modeling-agent | D5 min history, D6 features allowed, D7 offer cut-off |
| 4 | Delivery | Stop checks, approvals, tracing | Try to make an agent break a rule. Read `traces/hooklog.jsonl`. Optional OpenTelemetry | all, plus the hooks | which stops stay on, who approves release |
| 5 | Demonstrate | Proof on weeks the model never saw | `python -m handoff.run evaluate`. Then one run on a later holdout cutoff | eval-agent | D8 good enough to use |
| 6 | Close the loop | One scorecard, who owned each call | Read `reports/scorecard.md` end to end | orchestrator | all of them, in review |

## How the parts connect

Part 2 fixes the label. Part 3 builds on it. Part 4 puts the stop checks around everything already built.
Part 5 uses a cutoff the model has not seen. Suggested holdout: `cutoff_date: "2017-12-03"`, set once, after the model is frozen.
Part 6 reads the scorecard back.

Uplift is a next step. It is not built here.

## How to run a part with Claude Code

Start `claude` in the repo folder. The main session is the orchestrator (see `CLAUDE.md`). Ask it in plain words:

- Part 2: "Use the data-agent to build the label and run the leakage checks. Stop if a person-owned call is pending."
- Part 3: "Use the feature-agent, then the modeling-agent. Write proposals for anything a person owns."
- Part 5: "Use the eval-agent to evaluate the latest run and report."

The orchestrator should add a scorecard row after each step.
