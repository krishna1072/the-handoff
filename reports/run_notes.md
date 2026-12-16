# Run notes

- 2026-12-15 | label window sweep (D2 evidence) | runs: reports/sweep/runs/{signed, horizon_days-14, horizon_days-42}
  - Happened: 14/28/42-day sweep ran with .venv Python (system Python has no yaml). Leakage 5/5 in all three. AUC model 0.776 / 0.795 / 0.815, rule ~0.68.
  - Waiting on a person: review the scorecard row. D2 stays signed at 28; no proposal written. D6, D7, D8 still open.
- 2026-12-15 | Part 2 publish prep (no run) | session 483e162c
  - Happened: hook logging failed in this session after the shell moved to Downloads (a Bash call ran `cd` there). Hooks use relative paths, so log_tool.py and guard.py were not found. One Bash call ran but never reached traces/hooklog.jsonl; two more were blocked by the guard hook error. Gap in the log: 03:02:51 to 03:16:44 UTC. The restart put the session back in the repo folder, and 40ef6eb (hook paths now use ${CLAUDE_PROJECT_DIR}) stops it happening again.
  - Waiting on a person: push the commit.
- 2026-12-15 | Parts 1 and 2 revised to v5 (no run) | Happened: Part 1 now shows the six calls marked approved, the --ask prompt and the missing hooks. Part 2 picks them up and explains the leakage checks. Series page rows added (branch part1-scenarios). Waiting on a person: OK the Part 1 edit before Save and publish, push, and set the Part 2 date.
