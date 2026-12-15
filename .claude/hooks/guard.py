"""PreToolUse guard. Exit code 2 blocks the call and shows stderr to Claude.

Blocks:
  1. edits or writes to decisions/decision_log.md
  2. edits to config.yaml lines owned by a person or by agent_recommends
  3. writes into data/raw/
  4. Bash or PowerShell commands that delete files, run git push, or run pip install
  5. edits to the hook files and .claude/settings.json
  6. for named subagents, writes outside the files that agent may touch

It is a stop check, not a sandbox. A determined command can get around text matching.
Standard library only. Works with forward-slash and backslash paths.
"""
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import log_tool  # noqa: E402

WRITE_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
SHELL_TOOLS = {"Bash", "PowerShell"}

# Files each subagent may write. Anything else is blocked for that agent.
AGENT_SCOPE = {
    "data-agent": ["src/handoff/data.py", "src/handoff/label.py", "src/handoff/leakage.py",
                   "tests/", "decisions/proposals/"],
    "feature-agent": ["src/handoff/features.py", "tests/", "decisions/proposals/"],
    "modeling-agent": ["src/handoff/model.py", "tests/", "decisions/proposals/"],
    "eval-agent": [],
}

DELETE_WORDS = {"rm", "del", "erase", "rd", "rmdir", "ri", "remove-item", "unlink"}
WRAPPERS = {"sudo", "env", "cmd", "call", "start", "powershell", "pwsh", "bash", "sh", "command", "time", "nohup"}
WRITE_HINT = re.compile(r"(>|\btee\b|set-content|add-content|out-file|\bsed\s+-i|\bcp\b|\bmv\b|copy-item|move-item|\bcopy\b|\bmove\b|new-item|\btouch\b)", re.I)


def norm(p):
    return str(p or "").replace("\\", "/")


def rel_path(path, root):
    """Path relative to the project root if it is inside it, else the normalized path."""
    p, r = norm(path), norm(root).rstrip("/")
    if r and p.lower().startswith(r.lower() + "/"):
        return p[len(r) + 1:]
    return p[2:] if p.startswith("./") else p


def is_file(rel, name):
    return rel == name or rel.endswith("/" + name)


def in_dir(rel, d):
    d = d.rstrip("/") + "/"
    return rel.startswith(d) or ("/" + d) in rel


def read_text(path):
    try:
        with open(norm(path), encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def new_text_after_edit(tool, tool_input, old):
    """The file text after the edit, or None if we cannot tell."""
    if tool == "Write":
        return tool_input.get("content", "")
    if old is None:
        return None
    if tool == "Edit":
        o, n = tool_input.get("old_string", ""), tool_input.get("new_string", "")
        return old.replace(o, n) if tool_input.get("replace_all") else old.replace(o, n, 1)
    if tool == "MultiEdit":
        text = old
        for e in tool_input.get("edits", []):
            text = text.replace(e.get("old_string", ""), e.get("new_string", ""), 1)
        return text
    return None


def check_config(tool, tool_input, path):
    old = read_text(path)
    if old is None:
        return None  # new file, nothing to protect
    protected = [ln.strip() for ln in old.splitlines()
                 if re.search(r"owner:\s*(person|agent_recommends)\b", ln) and not ln.lstrip().startswith("#")]
    new = new_text_after_edit(tool, tool_input, old)
    if new is None:
        return "I cannot tell what this edit changes in config.yaml, so it is blocked."
    kept = {ln.strip() for ln in new.splitlines()}
    changed = [ln for ln in protected if ln not in kept]
    if changed:
        names = ", ".join(ln.split(":")[0] for ln in changed)
        return (f"config.yaml fields owned by a person or by agent_recommends cannot be edited by an agent ({names}). "
                "Write a proposal in decisions/proposals/ instead.")
    return None


def command_segments(cmd):
    return [s.strip() for s in re.split(r"[;&|\n(){}`'\"]+", cmd) if s.strip()]


def first_command(segment):
    for tok in segment.split():
        t = tok.lower().replace("\\", "/")
        if t in WRAPPERS or t.startswith("-") or re.fullmatch(r"/[a-z]", t) or "=" in t:
            continue
        t = t.rsplit("/", 1)[-1]
        return t[:-4] if t.endswith(".exe") else t
    return ""


def check_shell(cmd, root_hint=""):
    low = cmd.lower()
    for seg in command_segments(cmd):
        if first_command(seg) in DELETE_WORDS:
            return "Deleting files is not allowed for agents (rm, del, Remove-Item). Ask the person."
    if "remove-item" in low or re.search(r"\brmdir\b", low):
        return "Deleting files is not allowed for agents (rm, del, Remove-Item). Ask the person."
    if re.search(r"\bgit\s+(rm|clean)\b", low):
        return "Deleting files is not allowed for agents (git rm, git clean). Ask the person."
    if re.search(r"\bgit\b[^;&|\n]*\bpush\b", low):
        return "git push is not allowed for agents. The person pushes."
    if re.search(r"\bpip3?\s+install\b", low) or re.search(r"-m\s+pip\s+install\b", low) or "uv pip install" in low:
        return "pip install is not allowed for agents. Ask the person to install packages."
    norm_cmd = low.replace("\\", "/")
    if WRITE_HINT.search(norm_cmd):
        if "decisions/decision_log.md" in norm_cmd:
            return "decisions/decision_log.md is written by a person only."
        if re.search(r"data/raw", norm_cmd):
            return "data/raw/ is read-only for agents."
        if "config.yaml" in norm_cmd:
            return "config.yaml decision fields are edited by a person. Write a proposal instead."
        if re.search(r"\.claude/(settings|hooks)", norm_cmd):
            return "Hook and settings files are edited by a person only."
    return None


def check(payload):
    """Return a block reason, or None to allow."""
    tool = payload.get("tool_name", "")
    ti = payload.get("tool_input") or {}
    root = os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or ""

    if tool in SHELL_TOOLS:
        return check_shell(ti.get("command", ""))

    if tool in WRITE_TOOLS:
        path = ti.get("file_path") or ti.get("notebook_path") or ""
        rel = rel_path(path, root)
        if is_file(rel, "decisions/decision_log.md"):
            return "decisions/decision_log.md is written by a person only. Write a proposal in decisions/proposals/."
        if in_dir(rel, "data/raw"):
            return "data/raw/ is read-only for agents."
        if is_file(rel, ".claude/settings.json") or in_dir(rel, ".claude/hooks"):
            return "Hook and settings files are edited by a person only."
        if is_file(rel, "config.yaml"):
            reason = check_config(tool, ti, path)
            if reason:
                return reason
        scope = AGENT_SCOPE.get(payload.get("agent_type"))
        if scope is not None:
            if not any(rel == s or (s.endswith("/") and in_dir(rel, s)) or rel.endswith("/" + s.rstrip("/")) for s in scope):
                return (f"{payload.get('agent_type')} may not write {rel}. "
                        f"Allowed: {', '.join(scope) if scope else 'nothing'}. Hand the change to the orchestrator.")
    return None


def main():
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        return 0
    reason = check(payload)
    if reason:
        try:  # record the stop in the hook log, so a person can see it later
            rec = log_tool.make_record(payload)
            rec.update(event="PreToolUse", success=False, blocked=True, reason=reason)
            log_tool.append_line(log_tool.project_root(payload), rec)
        except Exception:
            pass
        print(f"BLOCKED by guard: {reason}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
