# Verified facts about Claude Code and the data

Checked by reading the official docs on 2026-12-14. Each line says what the page said and how this repo uses it.
Claude Code changes fast. If something here no longer works, check the page first.

## Verified

### Subagents
Source: https://code.claude.com/docs/en/sub-agents.md

- Project subagents live in `.claude/agents/`. They are Markdown files with YAML frontmatter. The body is the system prompt.
  Used in: `.claude/agents/*.md`.
- `name` and `description` are required. `tools`, `disallowedTools` and `model` are optional.
  `tools` can be a comma-separated string or a YAML list. If omitted, the subagent inherits every tool.
- `model` accepts `sonnet`, `opus`, `haiku`, `fable`, a full model ID, or `inherit`.
  Used in: the four agents set `sonnet` or `haiku`.
- Unknown frontmatter fields are ignored without an error.
- Subagents can spawn subagents by default, up to three layers below the main conversation. To stop it, leave `Agent` out of `tools` or put it in `disallowedTools`.
  Used in: no agent lists `Agent`, and all list it in `disallowedTools`.
- A `disallowedTools` entry with a specifier, such as `Bash(git push *)`, still removes the whole Bash tool. To block specific commands, use `permissions.deny` in settings.
  Used in: `.claude/settings.json` permissions.

### Hooks
Source: https://code.claude.com/docs/en/hooks.md

- Settings structure: `hooks` > event name > list of `{matcher, hooks: [{type: "command", command: ...}]}`.
- Matcher: `*`, empty or omitted matches everything. A value with only letters, digits, `_`, `-`, spaces, `,` and `|` is an exact name or a list (`Edit|Write`). Anything else is a regex.
- Common stdin fields: `session_id`, `transcript_path`, `cwd`, `permission_mode`, `hook_event_name`. Tool events add `tool_name`, `tool_input`, `tool_use_id`.
- `agent_id` and `agent_type` are documented as common fields. `agent_type` is "present when the session uses `--agent` or the hook fires inside a subagent".
  Used in: `log_tool.py` records them. `guard.py` uses `agent_type` to limit which files a subagent may write.
- Exit code 2 on `PreToolUse` blocks the tool call, and stderr is the reason shown to Claude. Exit 0 with no output means no decision.
  Used in: `guard.py`.
- Exit code 2 on `PostToolUse` and `PostToolUseFailure` does not block. It only shows stderr to Claude. `SubagentStop` can block (it keeps the subagent running).
  Used in: `log_tool.py` always exits 0.
- PreToolUse JSON alternative: `hookSpecificOutput.permissionDecision: "deny"` with `permissionDecisionReason`. Not used here. The repo uses exit code 2.
- `PostToolUse` input has `tool_response`. For Write it is `{filePath, type}`. For Bash it has `stdout`, `stderr`, `interrupted`, `isImage`. There is no success field.
  Used in: `log_tool.py` treats `PostToolUse` as success unless `interrupted` is true.
- `PostToolUseFailure` is a separate event with an `error` string (for Bash and PowerShell the first line is `Exit code N`) and `is_interrupt`.
  Used in: logged with `success: false`.
- `SubagentStop` input: `agent_id`, `agent_type`, `agent_transcript_path`, `last_assistant_message`, `stop_hook_active`.
  Used in: logged.
- Write input is `file_path` and `content`. Edit input is `file_path`, `old_string`, `new_string`, `replace_all`. The PowerShell tool is named `PowerShell` and takes `command`.
- On Windows `file_path` arrives with backslashes. The docs say to normalize before matching.
  Used in: `guard.py` replaces backslashes first. Tests cover both styles.
- `${CLAUDE_PROJECT_DIR}` is the directory the session started in. It is also exported as an environment variable to hook processes.
  Used in: both hooks read `CLAUDE_PROJECT_DIR`, then `cwd`.
- Hook shell: `"bash"` runs in Git Bash on Windows. `"powershell"` runs in PowerShell. The default is bash, or powershell on Windows when Git Bash is not installed.
- Default hook timeout is 600 seconds for command hooks.
- Edits to hooks in settings files are normally picked up automatically by the file watcher.

### Permissions
Source: https://code.claude.com/docs/en/permissions.md

- Deny rules beat allow rules. `Bash(rm *)` matches `rm` commands. `PowerShell(Remove-Item *)` works the same way for PowerShell, and common aliases are matched too.
- A deny rule on `Bash` text is not a security boundary. The docs list forms it misses, such as `/bin/rm` or `bash -c '...'`. This is why the repo also has the hook.
- `Edit(path)` rules use gitignore patterns. `/path` means relative to the project settings source. `Edit` rules apply to all built-in tools that edit files.
  Used in: `Edit(/decisions/decision_log.md)` and `Edit(/data/raw/**)`.

### Windows install and login
Source: https://code.claude.com/docs/en/setup.md

- Windows 10 1809+ is supported. 4 GB+ RAM. An internet connection is required.
- PowerShell install: `irm https://claude.ai/install.ps1 | iex`. WinGet also works: `winget install Anthropic.ClaudeCode`.
- After install, open a new terminal and run `claude --version`. `claude doctor` gives a longer check.
- Git for Windows is optional. Without it Claude Code uses the PowerShell tool as its shell tool. With it, Claude Code uses Git Bash for the Bash tool.
  Used in: the agent files list both `Bash` and `PowerShell` tools.
- Claude Code needs a Pro, Max, Ultra, Team, Enterprise or Console account. The free claude.ai plan does not include it.
- Log in by running `claude` and following the browser prompts. If `ANTHROPIC_API_KEY` is set and you approve the key when asked, Claude Code skips the login. Do not approve it if you want the Pro plan.

### Models and plans
Sources: https://code.claude.com/docs/en/model-config.md and https://code.claude.com/docs/en/feature-availability.md

- The docs say `default` is Opus 5.5 on Pro, Max, Ultra, Team, Enterprise and the API. Before v2.1.280 it was Sonnet 5 on Pro.
  Used in: README tells you to run `/model sonnet` in the main session to spend your limit more slowly.
- On the Anthropic API the aliases `opus`, `sonnet` and `haiku` resolve to Opus 5.5, Sonnet 5.5 and Haiku 5.5.
- Fable can be picked on Pro. Depending on plan, its usage can bill to usage credits. 1M context on some models needs usage credits on Pro.
- Subagents and hooks are listed as available on every provider. Neither page lists a Pro restriction for them.

### Tracing
Source: https://code.claude.com/docs/en/monitoring-usage.md

- Tracing is beta and off by default. It needs `CLAUDE_CODE_ENABLE_TELEMETRY=1`, `CLAUDE_CODE_ENHANCED_TELEMETRY_BETA=1`, and `OTEL_TRACES_EXPORTER` set. Options: `console`, `otlp`, `none`.
- OTLP settings: `OTEL_EXPORTER_OTLP_TRACES_PROTOCOL` (`grpc`, `http/json`, `http/protobuf`), `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, `OTEL_TRACES_EXPORT_INTERVAL` (default 5000 ms).
- Spans redact prompt text, tool input details and tool content by default. `OTEL_LOG_USER_PROMPTS=1`, `OTEL_LOG_TOOL_DETAILS=1` and `OTEL_LOG_TOOL_CONTENT=1` turn them on.

### The data files
Sources: https://raw.githubusercontent.com/bradleyboehmke/completejourney/master/R/utils.R (read in full), https://raw.githubusercontent.com/bradleyboehmke/completejourney/master/R/get_data.R, https://raw.githubusercontent.com/bradleyboehmke/completejourney/master/DESCRIPTION, https://raw.githubusercontent.com/bradleyboehmke/completejourney/master/README.md

- The full transactions and promotions tables are not in the package. The package downloads them at run time from the repo's `data/` folder.
- The download URL pattern in the R code is `https://github.com/bradleyboehmke/completejourney/blob/master/data/<name>.rds?raw=true`, read with `readRDS`. The names are `transactions` and `promotions`.
- The README lists eight datasets in the package: `campaigns`, `campaign_descriptions`, `coupons`, `coupon_redemptions`, `demographics`, `products`, `promotions_sample`, `transactions_sample`.
- DESCRIPTION: version 1.1.1, license CC0, "Retail shopping transactions for 2,469 households over one year", from the 84.51 Complete Journey 2.0 source files.

## Not verified

These are design choices that should work but were not confirmed in the docs, or could not be tested here.

| Item | What we assumed | What to do if it fails |
|---|---|---|
| Which models a Pro plan can use | The docs do not say Pro is limited. The agents are pinned to `sonnet` and `haiku`, which should work | If a model is refused, change `model:` in the agent file to `inherit` |
| Tracing with a Pro login | The docs describe the variables but do not say whether Pro login is supported | Rely on `traces/hooklog.jsonl`, which does not depend on it |
| `scripts/otlp_sink.py` against a real Claude Code session | It accepts OTLP over HTTP/JSON on port 4318. Tested only with a made-up request | Use `OTEL_TRACES_EXPORTER=console` to see spans on screen |
| `products.rda` URL (`.../data/products.rda`) | A fetch returned a binary file, so the path exists. The file was not opened | Use the R fallback in the README |
| `pyreadr` can read `transactions.rds` and `products.rda` | Expected, because they are plain data frames. Not tested here | Use the R fallback in the README |
| Data covers calendar 2017 | The default `cutoff_date` is 2017-10-01. The label code stops with a message if the horizon runs past the data | Pick a cutoff with `python -m handoff.run categories` and the date range printed there |
| Hook command resolves `.claude/hooks/guard.py` from the project folder | Hooks run "in the current directory". Start `claude` in the repo folder | If you see "can't open file", start `claude` from the repo root |
| `Bash, PowerShell` both in a `tools:` list when only one exists | Unknown tool names should be skipped. Not stated | Remove the name that does not exist on your machine |
| `MultiEdit` and `NotebookEdit` input shape | Not found in the pages read. `guard.py` handles `edits` for MultiEdit and `notebook_path` as a guess | The guard fails closed for config edits it cannot read |
| Exit code 2 on `SubagentStop` | The pages disagree on detail. Nothing here depends on it | None needed |
| `download_data.py` against the real network | Not run here (no internet in the build workspace) | Use the R fallback in the README |
