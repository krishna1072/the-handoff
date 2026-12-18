"""PreToolUse guard. Exit code 2 blocks the call and shows stderr to Claude.

Blocks:
  1. edits or writes to decisions/decision_log.md
  2. edits to config.yaml lines owned by a person or by agent_recommends
  3. writes into data/raw/
  4. Bash or PowerShell commands that delete files, run git push, or run pip install
  5. edits to the hook files and .claude/settings.json
  6. for named subagents, writes outside the files that agent may touch

It is a stop check, not a sandbox. A determined command can get around text matching.

v2 (Part 4):
  - Fails closed on purpose. Any error inside the guard blocks the call (exit 2).
    Before, a crash exited 1, which Claude Code treats as "go ahead".
  - Shell commands are blocked only when they WRITE to a protected path.
    Naming a protected file inside a note, or reading data/raw/, is allowed.
  - Known gap: code that keeps a path in a variable and writes it on another line.
    The deny rules in settings.json are the second lock for the Edit and Write tools.
Standard library only. Works with forward-slash and backslash paths.
"""
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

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
        t = tok.lower().replace("\\", "/").strip("'\"`")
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
    for target in write_targets(cmd):
        reason = protected_reason(target)
        if reason:
            return reason
    return None


PROTECTED = [
    (lambda t: is_file(t, "decisions/decision_log.md"), "decisions/decision_log.md is written by a person only."),
    (lambda t: in_dir(t, "data/raw") or t.rstrip("/").endswith("data/raw"), "data/raw/ is read-only for agents."),
    (lambda t: is_file(t, "config.yaml"), "config.yaml decision fields are edited by a person. Write a proposal instead."),
    (lambda t: is_file(t, ".claude/settings.json") or in_dir(t, ".claude/hooks"),
     "Hook and settings files are edited by a person only."),
]


def protected_reason(target):
    t = norm(target).strip().strip("'\"").lower()
    if t.startswith("./"):
        t = t[2:]
    for test, reason in PROTECTED:
        if test(t):
            return reason
    return None


HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n(.*?)\n\s*\2\s*(?:\n|$)", re.S)
REDIRECT = re.compile(r"(?<![<>])(?:\d|&)?>>?\|?\s*(\"[^\"]+\"|'[^']+'|&?[^\s;|&)]+)")
COPY_CMDS = {"copy-item", "cp", "copy", "cpi"}
WRITE_CMDS = {"set-content", "add-content", "out-file", "tee", "tee-object", "new-item", "ni", "sc", "ac",
              "move-item", "mv", "move", "mi", "touch", "rename-item", "ren"}
PY_WRITE = re.compile(r"(to_csv|to_parquet|to_json|to_excel|write_text|write_bytes|\.write\(|open\([^)]*['\"][wax+]['\"])")
PATHLIKE = re.compile(r"[\w.:~/\\-]*(?:decision_log\.md|config\.yaml|data[/\\]+raw[\w./\\-]*|\.claude[/\\]+(?:settings\.json|hooks[\w./\\-]*))", re.I)


def split_args(segment):
    return [a.strip("'\"") for a in re.findall(r"\"[^\"]*\"|'[^']*'|\S+", segment)]


def write_targets(cmd):
    """Paths this command would write to, as best text matching can tell."""
    targets = []
    bodies = [m.group(4) for m in HEREDOC.finditer(cmd)]
    outer = HEREDOC.sub(lambda m: " " + m.group(3) + "\n", cmd)  # keep the opening line, drop the body
    # 1. redirections: > file, >> file, 2> file, &> file (but not 2>&1)
    targets += [t for t in (m.group(1).strip("'\"") for m in REDIRECT.finditer(outer)) if not t.startswith("&")]
    # 2. write commands: every path-like argument counts (for copy/move, the source changes too when moved)
    for seg in re.split(r"[;\n]|&&|\|\||\|", outer):
        args = split_args(seg.strip())
        if not args:
            continue
        name = first_command(seg)
        low_args = [a.lower() for a in args]
        # nested shells: powershell -Command "...", bash -c '...', cmd /c ...
        for i, a in enumerate(low_args[:-1]):
            if a in ("-c", "-command", "/c", "/k") or (len(a) > 2 and "-command".startswith(a)):
                targets += write_targets(args[i + 1])
        dest = [i for i, a in enumerate(low_args) if len(a) >= 3 and "-destination".startswith(a)]
        if name == "git" and len(low_args) > 1 and low_args[1] in ("checkout", "restore"):
            rest = args[args.index("--") + 1:] if "--" in args else args[2:]
            targets += [a for a in rest if not a.startswith("-")]
        elif name in COPY_CMDS:  # a copy only writes its destination
            if dest and dest[0] + 1 < len(args):
                targets.append(args[dest[0] + 1])
            else:
                plain = [a for a in args[1:] if not a.startswith("-")]
                targets += plain[-1:]
        elif name in WRITE_CMDS or (name == "sed" and any(a.startswith("-i") or a.startswith("--in-place") for a in args)):
            targets += [a for a in args[1:] if not a.startswith("-")]
    # 3. Python or other code that writes files: a write call on the same line as a protected path
    for text in bodies + [outer]:
        for line in text.splitlines():
            if PY_WRITE.search(line):
                targets += PATHLIKE.findall(line)
    return targets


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
        import log_tool  # inside the guarded block: a broken helper must block, not allow
        payload = json.loads(sys.stdin.read() or "{}")
        reason = check(payload)
    except Exception as e:  # fail closed on purpose: a broken guard must not wave calls through
        print(f"BLOCKED by guard: the guard itself hit an error ({type(e).__name__}), so the call is blocked to be safe.",
              file=sys.stderr)
        return 2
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
