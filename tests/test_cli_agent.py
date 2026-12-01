"""Tests for scripts/cli_agent.py — the Codex / Antigravity subagent runner.

The contract is the exit code: 0 = the CLI ran and left a non-empty result,
3 = it could not run (missing, timed out, failed, empty). Fake `codex` / `agy`
executables are put first on PATH, so **no test reaches a real model**.
"""

import json
import os
import subprocess
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO, "scripts", "cli_agent.py")

FAKE = r'''
import json, os, sys, time
args = sys.argv[1:]
mode = os.environ.get("FAKE_MODE", "ok")
with open(os.environ["FAKE_ARGV"], "w", encoding="utf-8") as f:
    json.dump({"tool": sys.argv[0], "args": args, "stdin": sys.stdin.read()}, f)
if mode == "hang":
    time.sleep(30)
if mode == "fail":
    sys.exit(4)
if "-o" in args:  # codex
    if mode != "empty":
        open(args[args.index("-o") + 1], "w", encoding="utf-8").write("done")
else:  # agy
    if mode == "nonjson":
        print("not json")
    elif mode == "list":
        print("[]")
    elif mode == "denied":
        print(json.dumps({"status": "SUCCESS", "response": "",
                          "denied_actions": [{"action": "command", "display_name": "Bash"}]}))
    else:
        print(json.dumps({"status": "FAILED" if mode == "bad" else "SUCCESS",
                          "response": "" if mode == "empty" else "review ok"}))
'''


@pytest.fixture
def fakebin(tmp_path):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "fake_cli.py").write_text(FAKE, encoding="utf-8")
    for name in ("codex", "agy"):
        if os.name == "nt":
            (bindir / f"{name}.cmd").write_text(
                f'@"{sys.executable}" "%~dp0fake_cli.py" %*\r\n', encoding="utf-8")
        else:
            sh = bindir / name
            sh.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$(dirname "$0")/fake_cli.py" "$@"\n')
            sh.chmod(0o755)
    return bindir


def run(fakebin, tmp_path, *args, mode="ok"):
    env = dict(os.environ, PATH=str(fakebin) + os.pathsep + os.environ["PATH"],
               FAKE_MODE=mode, FAKE_ARGV=str(tmp_path / "argv.json"))
    r = subprocess.run([sys.executable, SCRIPT, *args], env=env,
                       capture_output=True, text=True, encoding="utf-8")
    return r


def seen(tmp_path):
    return json.loads((tmp_path / "argv.json").read_text(encoding="utf-8"))


def test_codex_ok_is_read_only_by_default_and_stdin_closed(fakebin, tmp_path):
    out = tmp_path / "o" / "last.md"
    r = run(fakebin, tmp_path, "codex", "do it", "--model", "m1", "--effort", "low",
            "--cwd", str(tmp_path), "--out", str(out))
    assert r.returncode == 0, r.stderr
    assert out.read_text(encoding="utf-8") == "done"
    s = seen(tmp_path)
    assert s["stdin"] == ""
    assert s["args"][s["args"].index("-s") + 1] == "read-only"
    assert "model_reasoning_effort=low" in s["args"]


def test_codex_write_flag_grants_workspace_write(fakebin, tmp_path):
    r = run(fakebin, tmp_path, "codex", "p", "--model", "m", "--cwd", str(tmp_path),
            "--out", str(tmp_path / "o.md"), "--write")
    assert r.returncode == 0, r.stderr
    s = seen(tmp_path)
    assert s["args"][s["args"].index("-s") + 1] == "workspace-write"


def test_agy_ok_writes_response_and_is_plan_mode(fakebin, tmp_path):
    out = tmp_path / "review.md"
    r = run(fakebin, tmp_path, "agy", "review", "--model", "g", "--cwd", str(tmp_path),
            "--out", str(out))
    assert r.returncode == 0, r.stderr
    assert out.read_text(encoding="utf-8") == "review ok"
    s = seen(tmp_path)
    assert s["args"][s["args"].index("--mode") + 1] == "plan"


def test_agy_refuses_write(fakebin, tmp_path):
    r = run(fakebin, tmp_path, "agy", "p", "--model", "g", "--cwd", str(tmp_path),
            "--out", str(tmp_path / "o.md"), "--write")
    assert r.returncode == 3
    assert not (tmp_path / "argv.json").exists()  # never launched


@pytest.mark.parametrize("tool,mode", [
    ("codex", "fail"), ("codex", "empty"),
    ("agy", "fail"), ("agy", "bad"), ("agy", "nonjson"), ("agy", "list"), ("agy", "empty"),
])
def test_cannot_run_cases_exit_3(fakebin, tmp_path, tool, mode):
    r = run(fakebin, tmp_path, tool, "p", "--model", "m", "--cwd", str(tmp_path),
            "--out", str(tmp_path / "o.md"), mode=mode)
    assert r.returncode == 3, r.stdout


def test_agy_denied_tool_is_named(fakebin, tmp_path):
    r = run(fakebin, tmp_path, "agy", "p", "--model", "g", "--cwd", str(tmp_path),
            "--out", str(tmp_path / "o.md"), mode="denied")
    assert r.returncode == 3
    assert "Bash" in r.stderr


def test_timeout_exits_3(fakebin, tmp_path):
    r = run(fakebin, tmp_path, "codex", "p", "--model", "m", "--cwd", str(tmp_path),
            "--out", str(tmp_path / "o.md"), "--timeout", "2", mode="hang")
    assert r.returncode == 3
    assert "초" in r.stderr


def test_stale_result_is_not_reused(fakebin, tmp_path):
    out = tmp_path / "o.md"
    out.write_text("old run", encoding="utf-8")
    r = run(fakebin, tmp_path, "codex", "p", "--model", "m", "--cwd", str(tmp_path),
            "--out", str(out), mode="empty")
    assert r.returncode == 3


@pytest.mark.parametrize("tool", ["codex", "agy"])
def test_missing_cli_exits_3(tmp_path, tool):
    env = dict(os.environ, PATH=str(tmp_path))
    r = subprocess.run([sys.executable, SCRIPT, tool, "p", "--model", "m",
                        "--cwd", str(tmp_path), "--out", str(tmp_path / "o.md")],
                       env=env, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 3
    assert "PATH" in r.stderr


def test_unlaunchable_cli_exits_3(tmp_path):
    # PATH 에는 있지만 실행되지 않는 바이너리 → Popen 의 OSError
    # (POSIX: exec format error, Windows: WinError 193)
    bindir = tmp_path / "bin"
    bindir.mkdir()
    bad = bindir / ("codex.exe" if os.name == "nt" else "codex")
    bad.write_bytes(b"\x00\x01not an executable")
    bad.chmod(0o755)
    env = dict(os.environ, PATH=str(bindir))
    r = subprocess.run([sys.executable, SCRIPT, "codex", "p", "--model", "m",
                        "--cwd", str(tmp_path), "--out", str(tmp_path / "o.md")],
                       env=env, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 3, r.stderr
    assert "Traceback" not in r.stderr


def test_missing_cwd_exits_3_without_launch(fakebin, tmp_path):
    r = run(fakebin, tmp_path, "codex", "p", "--model", "m",
            "--cwd", str(tmp_path / "nope"), "--out", str(tmp_path / "o.md"))
    assert r.returncode == 3
    assert not (tmp_path / "argv.json").exists()


@pytest.mark.parametrize("args", [
    ["codex", "p", "--out", "o.md"],             # --model 누락
    ["agy", "p", "--model", "m"],                # --out 누락
    ["gemini", "p", "--model", "m", "--out", "o.md"],  # 모르는 도구
])
def test_usage_error_exits_3_not_2(fakebin, tmp_path, args):
    # argparse 기본은 exit 2 — 게이트 계약에서 2 는 «중단 판정» 이라 오독된다
    r = run(fakebin, tmp_path, *args)
    assert r.returncode == 3, r.stderr
    assert not (tmp_path / "argv.json").exists()


def test_agy_never_gets_a_write_or_bypass_flag(fakebin, tmp_path):
    r = run(fakebin, tmp_path, "agy", "p", "--model", "g", "--effort", "high",
            "--cwd", str(tmp_path), "--out", str(tmp_path / "o.md"))
    assert r.returncode == 0, r.stderr
    args = seen(tmp_path)["args"]
    assert args.count("--mode") == 1 and args[args.index("--mode") + 1] == "plan"
    assert not any("skip-permissions" in x or "yolo" in x or "write" in x for x in args)
