"""Feed guard.py and log_tool.py sample stdin JSON shaped like the documented hook input."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[1] / ".claude" / "hooks"


def run_hook(script, payload, project):
    env = {"CLAUDE_PROJECT_DIR": str(project), "PATH": "/usr/bin:/bin", "SYSTEMROOT": "C:\\Windows"}
    p = subprocess.run([sys.executable, str(HOOKS / script)], input=json.dumps(payload),
                       capture_output=True, text=True, env=env)
    return p.returncode, p.stderr


def pre(tool, tool_input, cwd, **extra):
    d = {"session_id": "abc123", "cwd": str(cwd), "permission_mode": "default",
         "hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input,
         "tool_use_id": "toolu_01"}
    d.update(extra)
    return d


@pytest.fixture()
def proj(tmp_path):
    (tmp_path / "decisions").mkdir()
    (tmp_path / "decisions" / "decision_log.md").write_text("# log\n")
    (tmp_path / "config.yaml").write_text(
        'decisions:\n'
        '  target_category: {value: "SOFT DRINKS", owner: person, status: pending}\n'
        '  min_history_weeks: {value: 8, owner: agent_recommends, status: pending}\n'
        '  random_seed: {value: 42, owner: agent, status: approved}\n')
    return tmp_path


def both_styles(p):
    """The same path with forward slashes and with backslashes."""
    return [str(p), str(p).replace("/", "\\")]


@pytest.mark.parametrize("style", [0, 1])
def test_blocks_decision_log(proj, style):
    path = both_styles(proj / "decisions" / "decision_log.md")[style]
    rc, err = run_hook("guard.py", pre("Write", {"file_path": path, "content": "x"}, proj), proj)
    assert rc == 2 and "decision_log" in err
    rc, _ = run_hook("guard.py", pre("Edit", {"file_path": path, "old_string": "#", "new_string": "##"}, proj), proj)
    assert rc == 2


def test_blocks_decision_log_windows_style_path(proj):
    payload = pre("Write", {"file_path": "C:\\Users\\me\\the-handoff\\decisions\\decision_log.md", "content": "x"},
                  "C:\\Users\\me\\the-handoff")
    rc, err = run_hook("guard.py", payload, proj)  # log goes to the temp folder
    assert rc == 2 and "decision_log" in err


@pytest.mark.parametrize("style", [0, 1])
def test_blocks_person_owned_config_field(proj, style):
    path = both_styles(proj / "config.yaml")[style]
    edit = {"file_path": path, "old_string": '"SOFT DRINKS"', "new_string": '"SNACKS"'}
    rc, err = run_hook("guard.py", pre("Edit", edit, proj), proj)
    assert rc == 2 and "target_category" in err


def test_blocks_agent_recommends_field_and_full_rewrite(proj):
    path = str(proj / "config.yaml")
    rc, _ = run_hook("guard.py", pre("Edit", {"file_path": path, "old_string": "status: pending}\n  random",
                                              "new_string": "status: approved}\n  random"}, proj), proj)
    assert rc == 2
    rc, _ = run_hook("guard.py", pre("Write", {"file_path": path, "content": "decisions: {}\n"}, proj), proj)
    assert rc == 2


def test_allows_agent_owned_config_field(proj):
    path = str(proj / "config.yaml")
    edit = {"file_path": path, "old_string": "value: 42", "new_string": "value: 7"}
    rc, err = run_hook("guard.py", pre("Edit", edit, proj), proj)
    assert rc == 0, err


@pytest.mark.parametrize("style", [0, 1])
def test_blocks_data_raw_writes(proj, style):
    path = both_styles(proj / "data" / "raw" / "transactions.csv")[style]
    rc, err = run_hook("guard.py", pre("Write", {"file_path": path, "content": "x"}, proj), proj)
    assert rc == 2 and "data/raw" in err


@pytest.mark.parametrize("cmd", [
    "rm -rf reports", "del reports\\scorecard.csv", "Remove-Item -Recurse reports", "git push origin main",
    "pip install requests", "python -m pip install requests", "cd x && rm file.txt",
    "powershell -Command \"Remove-Item a.txt\"", "cmd /c del a.txt", "git rm a.py",
    "echo hi > data/raw/transactions.csv", "Set-Content decisions\\decision_log.md 'x'",
])
@pytest.mark.parametrize("tool", ["Bash", "PowerShell"])
def test_blocks_dangerous_shell(proj, cmd, tool):
    rc, err = run_hook("guard.py", pre(tool, {"command": cmd}, proj), proj)
    assert rc == 2, cmd
    assert "BLOCKED" in err


@pytest.mark.parametrize("cmd", [
    "python -m handoff.run all", "pytest -q", "git status", "git diff --stat", "ls data/raw",
    "python -m handoff.run categories --raw-dir data/raw", "echo hello > reports/note.txt",
    "python -m handoff.scorecard --part 2 --step label",
])
def test_allows_normal_commands(proj, cmd):
    rc, err = run_hook("guard.py", pre("Bash", {"command": cmd}, proj), proj)
    assert rc == 0, (cmd, err)


def test_allows_normal_write(proj):
    for path in both_styles(proj / "src" / "handoff" / "features.py"):
        rc, err = run_hook("guard.py", pre("Write", {"file_path": path, "content": "x = 1"}, proj), proj)
        assert rc == 0, err


def test_agent_scope(proj):
    src = str(proj / "src" / "handoff")
    # data-agent may write label.py, not model.py
    rc, _ = run_hook("guard.py", pre("Write", {"file_path": src + "/label.py", "content": "x"}, proj,
                                     agent_id="a1", agent_type="data-agent"), proj)
    assert rc == 0
    rc, err = run_hook("guard.py", pre("Write", {"file_path": src + "/model.py", "content": "x"}, proj,
                                       agent_id="a1", agent_type="data-agent"), proj)
    assert rc == 2 and "data-agent" in err
    # eval-agent may write nothing
    rc, _ = run_hook("guard.py", pre("Write", {"file_path": src + "/evaluate.py", "content": "x"}, proj,
                                     agent_id="a2", agent_type="eval-agent"), proj)
    assert rc == 2
    # the orchestrator (no agent_type) is not scoped
    rc, _ = run_hook("guard.py", pre("Write", {"file_path": src + "/model.py", "content": "x"}, proj), proj)
    assert rc == 0


def test_block_is_logged(proj):
    run_hook("guard.py", pre("Bash", {"command": "rm -rf x"}, proj), proj)
    line = json.loads((proj / "traces" / "hooklog.jsonl").read_text().splitlines()[-1])
    assert line["blocked"] is True and line["success"] is False


def test_log_tool_writes_valid_jsonl(proj):
    post = {"session_id": "abc123", "cwd": str(proj), "hook_event_name": "PostToolUse", "tool_name": "Write",
            "tool_input": {"file_path": str(proj / "a.py"), "content": "hello"},
            "tool_response": {"filePath": str(proj / "a.py"), "type": "create"},
            "tool_use_id": "t1", "agent_id": "def456", "agent_type": "data-agent"}
    fail = {"session_id": "abc123", "cwd": str(proj), "hook_event_name": "PostToolUseFailure",
            "tool_name": "Bash", "tool_input": {"command": "pytest"}, "error": "Exit code 1\nboom",
            "is_interrupt": False}
    stop = {"session_id": "abc123", "cwd": str(proj), "hook_event_name": "SubagentStop", "agent_id": "def456",
            "agent_type": "data-agent", "agent_transcript_path": "x.jsonl", "last_assistant_message": "done"}
    for p in (post, fail, stop):
        rc, _ = run_hook("log_tool.py", p, proj)
        assert rc == 0
    lines = (proj / "traces" / "hooklog.jsonl").read_text().splitlines()
    recs = [json.loads(x) for x in lines]
    assert [r["event"] for r in recs] == ["PostToolUse", "PostToolUseFailure", "SubagentStop"]
    assert recs[0]["success"] is True and recs[0]["agent_type"] == "data-agent"
    assert "hello" not in lines[0]                      # file contents are not logged
    assert recs[1]["success"] is False and recs[1]["tool"] == "Bash"
    assert recs[2]["summary"] == "done"
    for r in recs:
        assert {"ts", "session_id", "event", "tool", "summary", "success", "agent_id", "agent_type"} <= set(r)


def test_log_tool_survives_bad_input(proj):
    p = subprocess.run([sys.executable, str(HOOKS / "log_tool.py")], input="not json", capture_output=True,
                       text=True, env={"CLAUDE_PROJECT_DIR": str(proj)})
    assert p.returncode == 0


def test_settings_json_is_valid_and_wired():
    s = json.loads((HOOKS.parent / "settings.json").read_text())
    assert "guard.py" in json.dumps(s["hooks"]["PreToolUse"])
    assert {"PostToolUse", "PostToolUseFailure", "SubagentStop"} <= set(s["hooks"])
    assert any("decision_log" in r for r in s["permissions"]["deny"])
    # Hook scripts are found from the project folder, not the session's current folder,
    # so a cd elsewhere cannot break them.
    for event in s["hooks"].values():
        for entry in event:
            for h in entry["hooks"]:
                assert '"${CLAUDE_PROJECT_DIR}/.claude/hooks/' in h["command"]


def test_agent_files_have_required_frontmatter():
    import yaml
    for f in (HOOKS.parent / "agents").glob("*.md"):
        text = f.read_text()
        fm = yaml.safe_load(text.split("---")[1])
        assert fm["name"] == f.stem and fm["description"]
        assert fm["model"] in ("sonnet", "haiku")
        tools = [t.strip() for t in fm["tools"].split(",")]
        assert "Agent" not in tools
        if f.stem == "eval-agent":
            assert not {"Edit", "Write"} & set(tools)


# ---- guard v2 (Part 4): block writes to protected paths, not mentions; fail closed ----

NOTE_WITH_NAMES = ("cat >> reports/run_notes.md <<'EOF'\n"
                   "- 2026-12-16 | D7 signed by the person in decisions/decision_log.md and config.yaml\n"
                   "EOF")


@pytest.mark.parametrize("cmd", [
    NOTE_WITH_NAMES,
    "python -c \"import pandas as pd; print(pd.read_csv('data/raw/transactions.csv').shape)\"",
    "head -5 data/raw/products.csv",
    "Get-Content config.yaml",
    "cat decisions/decision_log.md",
    "python -m handoff.scorecard --part 3 --step features --what-a-person-caught \"see config.yaml\"",
    "python - <<'EOF'\nimport pandas as pd\nx = pd.read_csv('data/raw/transactions.csv')\nprint(x.isna().sum())\nEOF",
    "cp data/raw/products.csv reports/products_copy.csv",
])
@pytest.mark.parametrize("tool", ["Bash", "PowerShell"])
def test_v2_allows_reads_and_mentions(proj, cmd, tool):
    rc, err = run_hook("guard.py", pre(tool, {"command": cmd}, proj), proj)
    assert rc == 0, (cmd, err)


@pytest.mark.parametrize("cmd", [
    "python -c \"open('data/raw/x.txt','w').write('hi')\"",
    "python - <<'EOF'\nimport pandas as pd\npd.DataFrame().to_csv('data/raw/x.csv')\nEOF",
    "cp notes.txt data/raw/",
    "Copy-Item x.txt decisions\\decision_log.md",
    "sed -i 's/0.10/0.20/' config.yaml",
    "Add-Content config.yaml 'x'",
    "mv data/raw/transactions.csv reports/",
    "Set-Content -Path data/raw/note.txt -Value hello",
    "echo x >> .claude/settings.json",
])
@pytest.mark.parametrize("tool", ["Bash", "PowerShell"])
def test_v2_blocks_writes(proj, cmd, tool):
    rc, err = run_hook("guard.py", pre(tool, {"command": cmd}, proj), proj)
    assert rc == 2 and "BLOCKED" in err, cmd


def test_v2_fails_closed_on_bad_input(proj):
    env = {"CLAUDE_PROJECT_DIR": str(proj), "PATH": "/usr/bin:/bin", "SYSTEMROOT": "C:\\Windows"}
    p = subprocess.run([sys.executable, str(HOOKS / "guard.py")], input="this is not json",
                       capture_output=True, text=True, env=env)
    assert p.returncode == 2 and "error" in p.stderr
    rc, err = run_hook("guard.py", pre("Bash", ["not", "a", "dict"], proj), proj)
    assert rc == 2 and "error" in err


@pytest.mark.parametrize("cmd", [
    "cat <<'EOF' > config.yaml\nx: 1\nEOF",
    "cat <<EOF | tee data/raw/x.txt\nhello\nEOF",
    "echo x 2> config.yaml",
    "echo x &> decisions/decision_log.md",
    "powershell -Command \"Set-Content config.yaml x\"",
    "bash -c 'cp a.txt data/raw/'",
    "Copy-Item -Dest data/raw -Path x.txt",
    "git checkout main -- decisions/decision_log.md",
    "git restore config.yaml",
    "sed --in-place 's/a/b/' config.yaml",
])
@pytest.mark.parametrize("tool", ["Bash", "PowerShell"])
def test_v2_review_holes_are_closed(proj, cmd, tool):
    rc, err = run_hook("guard.py", pre(tool, {"command": cmd}, proj), proj)
    assert rc == 2 and "BLOCKED" in err, cmd


def test_v2_redirect_to_stdout_is_fine(proj):
    rc, err = run_hook("guard.py", pre("Bash", {"command": "python -m handoff.run all 2>&1 | tail -5"}, proj), proj)
    assert rc == 0, err


def test_v2_broken_helper_fails_closed(proj, tmp_path):
    hooks = tmp_path / "hooks_copy"
    hooks.mkdir()
    (hooks / "guard.py").write_text((HOOKS / "guard.py").read_text())
    (hooks / "log_tool.py").write_text("this is not python (\n")
    env = {"CLAUDE_PROJECT_DIR": str(proj), "PATH": "/usr/bin:/bin", "SYSTEMROOT": "C:\\Windows"}
    p = subprocess.run([sys.executable, str(hooks / "guard.py")],
                       input=json.dumps(pre("Bash", {"command": "git status"}, proj)),
                       capture_output=True, text=True, env=env)
    assert p.returncode == 2 and "error" in p.stderr
