# The Handoff

Code for **The Handoff**, a build log about letting AI agents build a small predictive model while a person owns the key calls.
The model answers one question: will a household buy a category in the next 4 weeks, yes or no.
The agents are Claude Code subagents. Hooks stop them when they reach for something that is not theirs, and a trace log shows what they did.
Series: [The Handoff on Medium](#) (link coming when Part 1 is out). Publication: Who Owns the Call? (medium.com/who-owns-the-call).

Data: The Complete Journey 2.0 from 84.51°, via the completejourney R package (CC0).

## The 4Ds map

| Part | 4D | The question | Where it lives in this repo |
|---|---|---|---|
| 1 | Why | What is the handoff, and what are the rules? | this README, `CLAUDE.md`, `reports/scorecard.md` |
| 2 | Data | Who owns the label? | `src/handoff/label.py`, `src/handoff/leakage.py`, `.claude/agents/data-agent.md` |
| 3 | Decisioning | Which inputs, and who gets the offer? | `src/handoff/features.py`, `src/handoff/model.py`, two agent files |
| 4 | Delivery | What can stop the model, and who approves it? | `.claude/settings.json`, `.claude/hooks/`, `traces/` |
| 5 | Demonstrate | Does it beat a simple rule on weeks it never saw? | `src/handoff/evaluate.py`, `.claude/agents/eval-agent.md` |
| 6 | Close the loop | Who owned each call? | `reports/scorecard.md`, `decisions/decision_log.md` |

More on each part in [docs/SERIES.md](docs/SERIES.md).

## Set up on Windows (PowerShell)

You need a Windows 10 or 11 laptop, an internet connection, and a Claude Pro plan.
Open PowerShell. Do not run it as Administrator.

**1. Install Python 3.11 or newer.**
Get it from https://www.python.org/downloads/windows/. Tick "Add python.exe to PATH" in the installer. Then check:

    python --version

**2. Install Git.**

    winget install --id Git.Git -e

Close PowerShell and open a new window. Check with `git --version`. Git for Windows also lets Claude Code use Git Bash. That is optional.

**3. Install Claude Code.**

    irm https://claude.ai/install.ps1 | iex

Close PowerShell, open a new window, and check:

    claude --version

**4. Get the code.** Use your own copy of this repo.

    git clone <your-repo-url> the-handoff
    cd the-handoff

**5. Make a virtual environment and install the packages.**

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    python -m pip install -e .

If PowerShell says scripts are disabled, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and try again.

**6. Download the data.**

    python scripts\download_data.py

This saves `transactions.csv` and `products.csv` in `data\raw\`. The folder is git-ignored.
If it fails, the script prints a short R fallback. It is two steps in R and no more.

**7. Run the tests.**

    python -m pytest -q

They use made-up data, so they do not need the download. All should pass.

**8. Start Claude Code in the repo folder.**

    claude

Start it from the repo folder, not from a parent folder. The hooks look for `.claude\hooks\` from there.

**9. Log in with your Pro plan.**
The first time, Claude Code opens a browser. Sign in to your claude.ai account. Pick the subscription login, not an API key.
If `ANTHROPIC_API_KEY` is set on your machine and Claude Code asks to use it, say no. In PowerShell, `Remove-Item Env:ANTHROPIC_API_KEY` clears it for this window.

**10. Pick a cheaper model for the main session.**
The docs say the default on Pro is Opus 5.5. That uses your limit faster. Type `/model sonnet`.
The four subagents are already set to Sonnet or Haiku.

## Run each part

Start `claude` in the repo folder. The main session is the orchestrator. Talk to it in plain words.

| Part | You run (PowerShell) | You say to Claude Code |
|---|---|---|
| 1 | `python -m pytest -q` and `python -m handoff.scorecard --help` | "Read CLAUDE.md and explain the three authority levels." |
| 2 | `python -m handoff.run categories` | "Use the data-agent to build the label and run the leakage checks." |
| 3 | `python -m handoff.run features`, then `train` | "Use the feature-agent, then the modeling-agent." |
| 4 | `Get-Content traces\hooklog.jsonl` | "Ask the data-agent to delete a file." The guard should stop it. |
| 5 | `python -m handoff.run evaluate` | "Use the eval-agent to evaluate the latest run." |
| 6 | open `reports\scorecard.md` | "Summarise the scorecard and list every call a person made." |

Before Part 2 you make the first calls yourself. Open `config.yaml` in an editor. Pick the target category from the list printed by `python -m handoff.run categories`. Set `horizon_days`, `cutoff_date` and `new_household_policy`. Change each status to `approved`. Write the call and the reason in `decisions\decision_log.md`.

You can also run the whole thing yourself, with no agents:

    python -m handoff.run all --scorecard-part 2

Without `--target`, it uses `target_category` from `config.yaml`. With a pending value it stops and tells you why.
A run with pending person-owned calls is a draft. It says so at the top.

To enter the calls at run time instead of editing `config.yaml`, add `--ask`:

    python -m handoff.run all --ask

It asks for each person-owned call and shows the value from `config.yaml`. Press Enter to keep it, or type a new one.
Answers count for that run only. They go in `reports\run_log.jsonl` under `entered_by_person`, and `config.yaml` is not changed.
Without `--ask` nothing waits: the run uses the values in `config.yaml`.

### Check the data's clock

The data stores trip times in New York time. To see what changes if they are read as UTC instead:

    python scripts\compare_clock.py

It prints the share of purchases and trips that move to another day and how many labels flip, and writes `reports\clock_check.json`.

### Try other values for the label calls

To see what each label call changes, one value at a time:

    python scripts\sweep.py

It runs the pipeline once with the signed values and once per alternative (window 14 or 42 days, three other cutoffs, including new households, 4 or 12 weeks of history). It prints buyers, households set aside and the score for each, and writes `reports\sweep.csv`. It never changes `config.yaml` or the decision log. Add `--only horizon_days` to try one call. That writes `reports\sweep_horizon_days.csv` and leaves the full table alone.

### What a run writes

Everything goes to `reports\runs\<run_id>\`: labels, a label report (including how many households had too little history and what was done with them), features, `feature_spec.json` (the window each feature uses), `leakage_report.json`, test scores, `metrics.md`, `calibration.csv`.
The scorecard is `reports\scorecard.csv` and `reports\scorecard.md`.

## Who owns which call

| Call | Owner | Config field | What the agent does |
|---|---|---|---|
| Target category | Person | `target_category` | Lists categories and their reach. Does not pick |
| Horizon (28 days) | Person | `horizon_days` | Reports what changes if it moves |
| Cutoff date | Person | `cutoff_date` | Checks the horizon fits inside the data |
| New households (too little history) | Person | `new_household_policy` | Counts them, writes them to a file, applies the policy a person chose |
| Minimum history weeks | Agent recommends, person approves | `min_history_weeks` | Proposes a value with evidence |
| Features allowed | Agent recommends, person approves | `features_allowed` | Proposes the list and what to drop |
| Cut-off for who gets the offer | Person | `offer_top_share` | Shows lift and capture at several shares |
| Model settings inside the model type | Agent | n/a | Decides, says what it tried |
| Leakage check design | Agent | n/a | Decides, a person reads the result |
| Is the model good enough to use | Person | n/a | Brings the evidence |

The guard hook stops agents from editing `decisions\decision_log.md`, any `config.yaml` line owned by a person or by `agent_recommends`, and anything in `data\raw\`.
It also stops file deletes, `git push` and `pip install`, and it limits each subagent to its own files. Details are in `.claude\hooks\guard.py`.

This is a stop check, not a sandbox. It matches text. A determined command could get around it. It is there to make the handoff visible.

## Optional: OpenTelemetry traces

The hook log in `traces\hooklog.jsonl` is always on. Claude Code can also export traces. The docs call this beta. See [traces/README.md](traces/README.md) for the PowerShell steps and a small local receiver.
Whether tracing works with a Pro login is not confirmed in the docs.

## Verified facts

Every Claude Code detail in this repo was checked against the official docs. See [docs/VERIFIED_FACTS.md](docs/VERIFIED_FACTS.md) for the facts, the URLs, and what could not be confirmed.

## Troubleshooting

| What you see | What to do |
|---|---|
| `python` is not recognized, or it opens the Microsoft Store | Reinstall Python and tick "Add to PATH". Or turn off the python app execution alias in Settings, Apps, Advanced app settings |
| `claude` is not recognized | Open a new PowerShell window. If it still fails, see https://code.claude.com/docs/en/troubleshoot-install.md |
| `ModuleNotFoundError: handoff` | Run `python -m pip install -e .` with the virtual environment active |
| Scripts are disabled when activating the venv | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| The download fails | Run the R fallback the script prints. Check your network or proxy |
| Hook error about a missing file, or every tool call blocked by a hook error | Start `claude` from the repo folder. If the session moved to another folder with `cd`, exit and run `claude --continue` from the repo folder. The hooks now find their scripts through `${CLAUDE_PROJECT_DIR}`, so this should not happen again |
| The guard blocks something you want | Do it yourself in PowerShell. That is the point of the stop |
| Claude Code asks about an API key | Say no. Use the browser login with your Pro plan |
| "Usage limit reached" | Pro has limits. Use `/model sonnet`, run one agent at a time, and wait for the reset |
| `target_category is still pending` | Expected. A person owns it. Edit `config.yaml` |
| The horizon runs past the end of the data | Pick an earlier `cutoff_date` |

## License

Code: MIT, see [LICENSE](LICENSE). The data has its own terms (CC0 through the completejourney package) and is not stored in this repo.
