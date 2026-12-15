"""Hook logger. Appends one JSON line per event to traces/hooklog.jsonl.

Used for PostToolUse, PostToolUseFailure and SubagentStop. Standard library only.
It never blocks and never fails: any problem is swallowed so Claude Code keeps going.
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


def project_root(payload):
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd())


def summarize(tool, tool_input):
    """A short line about the call. File contents are never logged, only the path and size."""
    ti = tool_input or {}
    if tool in ("Bash", "PowerShell"):
        return str(ti.get("command", ""))[:200]
    if "file_path" in ti:
        extra = f" ({len(ti['content'])} chars)" if isinstance(ti.get("content"), str) else ""
        return str(ti["file_path"])[:200] + extra
    for key in ("pattern", "path", "url", "description"):
        if key in ti:
            return f"{key}={str(ti[key])[:160]}"
    return ""


def make_record(payload):
    event = payload.get("hook_event_name", "")
    tool = payload.get("tool_name")
    resp = payload.get("tool_response")
    if event == "PostToolUseFailure":
        success = False
    elif event == "PostToolUse":
        success = not (isinstance(resp, dict) and resp.get("interrupted"))
    else:
        success = None
    if event == "SubagentStop":
        summary = str(payload.get("last_assistant_message", ""))[:200]
    else:
        summary = summarize(tool, payload.get("tool_input"))
    rec = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "session_id": payload.get("session_id"),
        "event": event,
        "tool": tool,
        "summary": summary,
        "success": success,
        "agent_id": payload.get("agent_id"),
        "agent_type": payload.get("agent_type"),
    }
    if event == "PostToolUseFailure":
        rec["error"] = str(payload.get("error", ""))[:200]
    if event == "SubagentStop":
        rec["agent_transcript_path"] = payload.get("agent_transcript_path")
    return rec


def append_line(root, rec):
    path = Path(root) / "traces" / "hooklog.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def main():
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        append_line(project_root(payload), make_record(payload))
    except Exception as e:  # never break the session
        print(f"log_tool: {e}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
