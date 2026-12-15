# Proposals

This is where agents put calls that are not theirs to make.

## The flow

1. An agent reaches a call that a person owns, or one it may only recommend.
2. It stops and writes a file here, copied from `_TEMPLATE.md`. Name it `NNN-short-name.md`.
3. The orchestrator tells the person which proposal needs a call.
4. The person reads it, decides, and writes the answer in `decisions/decision_log.md`.
5. If a value changes, the person edits `config.yaml` by hand and sets the status to `approved`.
6. The orchestrator adds a scorecard row. `whose_call` says who made it.

Agents never edit `decision_log.md`. They never edit a `config.yaml` line owned by a person or
by `agent_recommends`. A hook enforces both.
