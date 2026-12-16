"""Tests for hooks/lib/session-log-dir.sh (via hooks/log-agent.sh).

Why: docs/directory-structure.md calls production/session-logs/ gitignored, but
no hook made it so, and two projects had to pull committed hook logs back out
(2026-12-09). The hook now drops a self-ignoring .gitignore there — and must
never overwrite one the project wrote to opt out.
"""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from posix_bash import BASH, requires_bash  # noqa: E402

pytestmark = requires_bash

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(REPO, "hooks", "log-agent.sh")


def run_hook(cwd):
    proc = subprocess.run([BASH, HOOK], cwd=str(cwd), input="{}", capture_output=True,
                          text=True, encoding="utf-8", errors="replace")
    assert proc.returncode == 0, proc.stderr


def untracked(cwd):
    out = subprocess.run(["git", "status", "--porcelain", "-uall"], cwd=str(cwd),
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return [line[3:] for line in out.splitlines()]


def test_logs_are_ignored_by_default(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=str(tmp_path), check=True)
    run_hook(tmp_path)
    assert os.path.exists(tmp_path / "production" / "session-logs" / "agent-audit.log")
    assert untracked(tmp_path) == []


def test_project_gitignore_is_left_alone(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=str(tmp_path), check=True)
    logs = tmp_path / "production" / "session-logs"
    logs.mkdir(parents=True)
    (logs / ".gitignore").write_text("# we commit our session logs\n", encoding="utf-8")
    run_hook(tmp_path)
    assert (logs / ".gitignore").read_text(encoding="utf-8") == "# we commit our session logs\n"
    assert "production/session-logs/agent-audit.log" in untracked(tmp_path)
