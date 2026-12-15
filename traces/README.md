# Traces

Two records of what the agents did. Files here are git-ignored except this one.

## 1. The hook log: `traces/hooklog.jsonl` (always on)

The hooks in `.claude/settings.json` write one JSON line per event:

| field | meaning |
|---|---|
| ts | UTC time |
| session_id | the Claude Code session |
| event | PostToolUse, PostToolUseFailure, SubagentStop, or PreToolUse (only when the guard blocked something) |
| tool | Bash, Write, Edit, Read and so on |
| summary | the command, or the file path and size. File contents are not logged |
| success | true or false |
| agent_id, agent_type | which subagent made the call. Empty for the main session |
| blocked, reason | only on guard blocks |

Read it in PowerShell:

    Get-Content traces\hooklog.jsonl | ForEach-Object { $_ | ConvertFrom-Json } | Format-Table ts, agent_type, tool, summary, success

The log can hold command text. Check it before you share it.

## 2. OpenTelemetry traces (optional, beta)

Claude Code can export traces. The docs call this beta, and it is off by default.
Details and sources are in `docs/VERIFIED_FACTS.md`.

Window 1, start the local receiver from the repo folder:

    python scripts\otlp_sink.py

Window 2, set the variables, then start Claude Code:

    $env:CLAUDE_CODE_ENABLE_TELEMETRY = "1"
    $env:CLAUDE_CODE_ENHANCED_TELEMETRY_BETA = "1"
    $env:OTEL_TRACES_EXPORTER = "otlp"
    $env:OTEL_EXPORTER_OTLP_TRACES_PROTOCOL = "http/json"
    $env:OTEL_EXPORTER_OTLP_TRACES_ENDPOINT = "http://localhost:4318/v1/traces"
    claude

Spans go to `traces/otel_traces.jsonl`, one line per request.

By default the spans hide prompt text and tool details. To see more, set
`OTEL_LOG_USER_PROMPTS=1`, `OTEL_LOG_TOOL_DETAILS=1` or `OTEL_LOG_TOOL_CONTENT=1`. Think before you do.
They can put your file paths, commands and data into the trace file.

To just look at a trace on screen: set `$env:OTEL_TRACES_EXPORTER = "console"`. It will print into the terminal.

Not confirmed in the docs: whether tracing works with a Pro login. If no spans arrive, the hook log is still complete.
