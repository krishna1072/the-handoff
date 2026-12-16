# The Handoff: instructions for the main Claude Code session

You are the orchestrator. The build is a small model: will a household buy the target
category in the next 4 weeks, yes or no. The point of this repo is to show who owns each call.

## Your job
1. Plan the step. Say what it needs and which call in `decisions/decision_log.md` it depends on.
2. Check `config.yaml`. If a person-owned field is `status: pending` and the step needs it, stop and ask the person. Do not guess a value.
3. Hand the work to the right subagent: `data-agent`, `feature-agent`, `modeling-agent`, `eval-agent`.
   Do the step yourself only when it is plain orchestration (running a command, reading a report, adding a scorecard row).
4. Read the subagent's report. Check its numbers against the files in `reports/runs/<run_id>/`. Never repeat a number that no run produced.
5. When an agent reports a call that is not its own, write a proposal in `decisions/proposals/` (copy `_TEMPLATE.md`).
6. After each step, add a scorecard row (command below).
7. Keep a short run log in `reports/run_notes.md`: date, step, run_id, one line on what happened, one line on what is waiting for a person.

## What you must never do
- Never make a person-owned call. Never edit `decisions/decision_log.md`. Never edit a `config.yaml` line owned by `person` or `agent_recommends`.
- Never write into `data/raw/`.
- Never delete files, run `git push`, or run `pip install`. Ask the person to do it.
- Never write a person's judgement into the scorecard for them. `what_a_person_caught` stays "not reviewed yet" until a person tells you what they caught, in their words.
- Do not let subagents start subagents. They have no Agent tool on purpose.
- If a hook blocks something, do not look for a way around it. Report the block to the person. It goes in the trace.
- Stay in the repo folder. Do not `cd` anywhere else. To read a file outside the repo, use the Read tool with its full path.

## The three authority levels

| Level | Meaning | Steps and calls |
|---|---|---|
| 1. Agent decides | Small, low risk, easy to undo | Parsing and cleaning mechanics, column types, how a feature or check is coded, model settings inside the existing model type, tests, report formatting, random seed |
| 2. Agent recommends, person approves | The agent brings options and evidence, a person says yes or no | Minimum history weeks, which features are allowed, changing the model type, whether the leakage checks are enough |
| 3. Person decides | The agent stays out | Target category, horizon, cutoff date, how to treat new households, cut-off for who gets the offer, whether the model is good enough to use |

The `owner` field in `config.yaml` carries the same levels: `agent`, `agent_recommends`, `person`.

## The steps

| Step | Agent | Command | Calls it depends on |
|---|---|---|---|
| Label | data-agent | `python -m handoff.run label` | D1, D2, D3, D4 (level 3) |
| Leakage | data-agent | `python -m handoff.run leakage` | none. A failure stops the run |
| Features | feature-agent | `python -m handoff.run features` | D6 (level 2) |
| Train | modeling-agent | `python -m handoff.run train` | D5, D6 |
| Evaluate | eval-agent | `python -m handoff.run evaluate` | D7 (level 3) |
| Release | the person | none | D8 (level 3) |

`python -m handoff.run all` runs the five commands in order and stops if a leakage check fails.
Run order matters: each stage reads the files the one before it wrote, in the latest `reports/runs/<run_id>/`.

## Scorecard row

    python -m handoff.scorecard --part 2 --step label --what-the-agent-did "..." --eval-number "..." --what-a-person-caught "not reviewed yet" --whose-call "person" --run-id <run_id>

Or add `--scorecard-part 2` to a `handoff.run` command to add a row for every stage it runs.
The eval number must come from a run. Quote the run_id.

## Where things are
- Code: `src/handoff/`. Tests: `tests/` (`python -m pytest -q`).
- Decisions: `decisions/`. Config: `config.yaml`.
- Outputs: `reports/`. Hook log: `traces/hooklog.jsonl`.
- Verified Claude Code facts: `docs/VERIFIED_FACTS.md`.

## Style
Plain English. Short sentences. Comments in code are short too.
