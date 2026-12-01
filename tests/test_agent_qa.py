"""Tests for scripts/agent_qa.py — the agent-play QA driver.

The game bridge is replaced by a fake `hera-agent-unity` (AGENT_QA_HERA points at a
Python stub), so no test needs Unity. The contract under test is the exit code:
step 0/1/2/3, run 0/2/3, check 0/1/2, promote 0/2.
"""

import json
import os
import subprocess
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO, "scripts", "agent_qa.py")
sys.path.insert(0, os.path.join(REPO, "scripts"))
import agent_qa  # noqa: E402
from gate_report import is_valid  # noqa: E402

FAKE_HERA = r'''
import json, os, sys
if "exec" not in sys.argv:  # editor stop/play
    print("ok")
    sys.exit(0)
code = sys.stdin.read()
mode = os.environ.get("FAKE_MODE", "ok")
if mode == "nosentinel":
    print('{"success":false,"code":"APPROVAL_REQUIRED"}')
    sys.exit(1)
payload = code[code.index('@"') + 2: code.rindex('");')].replace('""', '"')
step = json.loads(payload)
counter = os.environ["FAKE_COUNTER"]
n = int(open(counter).read()) if os.path.exists(counter) else 0
open(counter, "w").write(str(n + 1))
status = "pass"
if step["do"] == "expect" and mode == "fail_expect":
    status = "fail"
if step["do"] == "wait_until" and mode == "pending_then_pass" and n < 3:
    status = "pending"
if step["do"] == "wait_until" and mode == "always_pending":
    status = "pending"
if step["do"] == "expect" and mode == "fail_no_evidence":
    status = "fail"
if step["do"] == "checkpoint":
    if mode == "fail_no_evidence":
        print("bridge gone")
        sys.exit(1)
    open(step["path"], "wb").write(b"png")
print(json.dumps({"sentinel": "__AGENT_QA_OK__", "run": step.get("run"), "id": step.get("id", 0),
                  "status": status, "detail": "fake", "scene": "Shop", "frame": n,
                  "playing": mode != "notplaying", "elements": []}))
'''

MACRO = {
    "tc": "TC-shop-01",
    "scene": "Shop",
    "steps": [
        {"id": 1, "do": "click", "target": "Canvas/Shop/BuyBtn"},
        {"id": 2, "do": "wait_until", "target": "Canvas/HUD/Gold", "text": "0", "timeout_s": 5},
        {"id": 3, "do": "checkpoint", "name": "after-buy"},
    ],
}


@pytest.fixture
def env(tmp_path, monkeypatch):
    stub = tmp_path / "fake_hera.py"
    stub.write_text(FAKE_HERA, encoding="utf-8")
    e = dict(os.environ, AGENT_QA_HERA=str(stub), FAKE_COUNTER=str(tmp_path / "n.txt"))
    return e


def run(args, env, mode="ok"):
    e = dict(env, FAKE_MODE=mode)
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True,
                          text=True, encoding="utf-8", env=e, timeout=60)


def write(tmp_path, macro, name="m.json"):
    p = tmp_path / name
    p.write_text(json.dumps(macro), encoding="utf-8")
    return str(p)


# ---------------------------------------------------------------- check

def test_check_valid_macro_passes(tmp_path, env):
    assert run(["check", write(tmp_path, MACRO)], env).returncode == 0


def test_check_without_oracle_warns(tmp_path, env):
    macro = {"tc": "T", "scene": "Shop", "steps": [{"id": 1, "do": "click", "target": "A"}]}
    assert run(["check", write(tmp_path, macro)], env).returncode == 1


@pytest.mark.parametrize("bad_step", [
    {"id": 1, "do": "press"},                                   # press without key
    {"id": 1, "do": "press", "key": "space", "hold_s": 11},
    {"id": 1, "do": "click", "target": "A", "key": "space"},    # key only for press
    {"id": 1, "do": "call", "type": "Game.Cheats"},             # call without method
    {"id": 1, "do": "call", "method": "Add"},                   # neither type nor target
    {"id": 1, "do": "call", "type": "T", "target": "A", "component": "C", "method": "Add"},
    {"id": 1, "do": "call", "target": "A", "method": "Add"},    # target without component
    {"id": 1, "do": "call", "type": "T", "method": "Add", "args": [100]},  # non-string arg
    {"id": 1, "do": "loop"},                                    # unknown verb
    {"id": 1, "do": "click"},                                   # missing target
    {"id": 1, "do": "wait_until", "target": "A", "timeout_s": 31},
    {"id": 1, "do": "expect", "target": "A", "match": "regex"},
    {"id": 1, "do": "expect", "target": "A", "typo": True},
    {"id": 0, "do": "expect", "target": "A"},
])
def test_check_rejects_bad_steps(tmp_path, env, bad_step):
    macro = {"tc": "T", "scene": "Shop", "steps": [bad_step]}
    assert run(["check", write(tmp_path, macro)], env).returncode == 2


def test_check_rejects_duplicate_ids_and_wait_budget():
    steps = [{"id": 1, "do": "expect", "target": "A"}, {"id": 1, "do": "expect", "target": "B"}]
    errors, _ = agent_qa.validate({"tc": "T", "scene": "Shop", "steps": steps})
    assert any("unique" in e for e in errors)
    waits = [{"id": i, "do": "wait_until", "target": "A", "timeout_s": 30} for i in range(1, 12)]
    errors, _ = agent_qa.validate({"tc": "T", "scene": "Shop", "steps": waits})
    assert any("add up" in e for e in errors)


def test_check_report_is_a_valid_envelope(tmp_path, env):
    out = run(["check", write(tmp_path, MACRO)], env).stdout
    assert is_valid(json.loads(out))


# ---------------------------------------------------------------- step

def test_step_pass_and_log(tmp_path, env):
    log = tmp_path / "run"
    r = run(["step", "--project", "P", "--log", str(log), '{"run":"r","id":1,"do":"click","target":"A"}'], env)
    assert r.returncode == 0
    entry = json.loads((log / "steps.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert entry["result"]["status"] == "pass"


def test_step_fail_is_2(env):
    assert run(["step", "--project", "P", '{"do":"expect","target":"A"}'], env, "fail_expect").returncode == 2


def test_step_pending_is_1(env):
    assert run(["step", "--project", "P", '{"do":"wait_until","target":"A"}'], env, "always_pending").returncode == 1


def test_step_without_sentinel_cannot_run(env):
    r = run(["step", "--project", "P", '{"do":"snapshot"}'], env, "nosentinel")
    assert r.returncode == 3
    assert "no bridge answer" in r.stderr


def test_step_missing_hera_cannot_run(env):
    e = dict(env, AGENT_QA_HERA="definitely-not-a-real-hera-binary")
    assert run(["step", "--project", "P", '{"do":"snapshot"}'], e).returncode == 3


# ---------------------------------------------------------------- run

def test_run_all_pass(tmp_path, env):
    out = tmp_path / "runs" / "r1"
    r = run(["run", "--project", "P", "--out", str(out), write(tmp_path, MACRO)], env)
    assert r.returncode == 0, r.stdout + r.stderr
    report = json.loads((out / "result.json").read_text(encoding="utf-8"))
    assert is_valid({k: report[k] for k in ("gate", "status", "exit_code", "reason", "next_action", "evidence")})
    assert report["tc"] == "TC-shop-01" and report["status"] == "PASS"
    assert (out / "checkpoint-after-buy.png").exists()
    assert len((out / "steps.jsonl").read_text(encoding="utf-8").splitlines()) == 3


def test_run_polls_wait_until(tmp_path, env):
    out = tmp_path / "r2"
    assert run(["run", "--project", "P", "--out", str(out), write(tmp_path, MACRO)], env, "pending_then_pass").returncode == 0


def test_run_failed_expect_is_2_with_screenshot(tmp_path, env):
    macro = {"tc": "T", "scene": "Shop", "steps": [{"id": 1, "do": "expect", "target": "A", "text": "x"}]}
    out = tmp_path / "r3"
    r = run(["run", "--project", "P", "--out", str(out), write(tmp_path, macro)], env, "fail_expect")
    assert r.returncode == 2
    report = json.loads((out / "result.json").read_text(encoding="utf-8"))
    assert report["evidence"][0]["step"] == 1
    assert (out / "fail-01.png").exists()


def test_run_requires_play_mode(tmp_path, env):
    out = tmp_path / "r4"
    assert run(["run", "--project", "P", "--out", str(out), write(tmp_path, MACRO)], env, "notplaying").returncode == 3


def test_run_invalid_macro_cannot_run(tmp_path, env):
    out = tmp_path / "r5"
    bad = write(tmp_path, {"tc": "T", "scene": "Shop", "steps": [{"id": 1, "do": "press"}]})
    assert run(["run", "--project", "P", "--out", str(out), bad], env).returncode == 3


# ---------------------------------------------------------------- promote

def test_promote_keeps_passed_actions_only(tmp_path, env):
    run_dir = tmp_path / "session"
    run_dir.mkdir()
    lines = [
        {"step": {"do": "snapshot"}, "result": {"status": "pass"}},
        {"step": {"run": "r", "id": 7, "do": "click", "target": "Wrong"}, "result": {"status": "fail"}},
        {"step": {"run": "r", "id": 8, "do": "click", "target": "BuyBtn"}, "result": {"status": "pass"}},
        {"step": {"run": "r", "id": 8, "do": "click", "target": "BuyBtn"}, "result": {"status": "pass"}},  # resend
        {"step": {"run": "r", "id": 9, "do": "expect", "target": "Gold", "text": "0"}, "result": {"status": "pass"}},
    ]
    (run_dir / "steps.jsonl").write_text("\n".join(json.dumps(x) for x in lines), encoding="utf-8")
    dest = tmp_path / "tests" / "agent-qa" / "TC.json"
    r = run(["promote", str(run_dir), "--tc", "TC", "--scene", "Shop", "--to", str(dest)], env)
    assert r.returncode == 0, r.stderr
    macro = json.loads(dest.read_text(encoding="utf-8"))
    assert [s["target"] for s in macro["steps"]] == ["BuyBtn", "Gold"]
    assert [s["id"] for s in macro["steps"]] == [1, 2]
    assert "run" not in macro["steps"][0]


def test_promote_without_oracle_refuses(tmp_path, env):
    run_dir = tmp_path / "s2"
    run_dir.mkdir()
    (run_dir / "steps.jsonl").write_text(json.dumps(
        {"step": {"id": 1, "do": "click", "target": "A"}, "result": {"status": "pass"}}), encoding="utf-8")
    assert run(["promote", str(run_dir), "--tc", "T", "--scene", "S", "--to", str(tmp_path / "x.json")], env).returncode == 2


def test_csharp_call_escapes_quotes():
    code = agent_qa.csharp_call({"do": "expect", "target": "A", "text": 'say "hi"'})
    assert code.startswith('return AgentQa.Bridge.Handle(@"')
    # JSON escapes the quote as \" and the verbatim string doubles it: \""
    assert '\\""hi\\""' in code


def test_check_requires_scene(tmp_path, env):
    macro = {"tc": "T", "steps": [{"id": 1, "do": "expect", "target": "A"}]}
    assert run(["check", write(tmp_path, macro)], env).returncode == 2


def test_run_wrong_scene_cannot_run(tmp_path, env):
    macro = dict(MACRO, scene="Title")
    assert run(["run", "--project", "P", "--out", str(tmp_path / "r6"), write(tmp_path, macro)], env).returncode == 3


def test_check_rejects_bad_state_and_stray_timeout(tmp_path, env):
    for step in ({"id": 1, "do": "expect", "target": "A", "state": "disabled"},
                 {"id": 1, "do": "expect", "target": "A", "timeout_s": 5}):
        macro = {"tc": "T", "scene": "Shop", "steps": [step]}
        assert run(["check", write(tmp_path, macro)], env).returncode == 2


def test_run_without_oracle_cannot_judge(tmp_path, env):
    macro = {"tc": "T", "scene": "Shop", "steps": [{"id": 1, "do": "click", "target": "A"}]}
    assert run(["run", "--project", "P", "--out", str(tmp_path / "r7"), write(tmp_path, macro)], env).returncode == 3


def test_run_fail_stays_fail_when_evidence_collection_breaks(tmp_path, env):
    macro = {"tc": "T", "scene": "Shop", "steps": [{"id": 1, "do": "expect", "target": "A", "text": "x"}]}
    out = tmp_path / "r8"
    r = run(["run", "--project", "P", "--out", str(out), write(tmp_path, macro)], env, "fail_no_evidence")
    assert r.returncode == 2
    report = json.loads((out / "result.json").read_text(encoding="utf-8"))
    assert "evidence_error" in report["evidence"][0]


def test_run_uses_a_fresh_run_id_each_time(tmp_path, env):
    out = tmp_path / "same"
    ids = []
    for _ in range(2):
        assert run(["run", "--project", "P", "--out", str(out), write(tmp_path, MACRO)], env).returncode == 0
        ids.append(json.loads((out / "result.json").read_text(encoding="utf-8"))["run"])
    assert ids[0] != ids[1]


# ---------------------------------------------------------------- L2: press · call

L2_MACRO = {
    "tc": "TC-jump-01",
    "scene": "Shop",
    "steps": [
        {"id": 1, "do": "press", "key": "space"},
        {"id": 2, "do": "press", "key": "<Keyboard>/leftArrow", "hold_s": 0.5},
        {"id": 3, "do": "call", "type": "Game.Cheats", "method": "SetGold", "args": ["100"]},
        {"id": 4, "do": "call", "target": "Player", "component": "PlayerState", "method": "Hp", "text": "3"},
    ],
}


def test_check_accepts_press_and_call_with_text_as_oracle(tmp_path, env):
    # The only oracle here is `call` + `text`, checked by the bridge against the return value.
    assert run(["check", write(tmp_path, L2_MACRO)], env).returncode == 0


def test_check_call_without_text_is_no_oracle():
    steps = [{"id": 1, "do": "press", "key": "space"},
             {"id": 2, "do": "call", "type": "Game.Cheats", "method": "SetGold", "args": ["100"]}]
    errors, warnings = agent_qa.validate({"tc": "T", "scene": "Shop", "steps": steps})
    assert not errors and warnings


def test_run_sends_press_and_call_to_the_bridge(tmp_path, env):
    out = tmp_path / "l2"
    r = run(["run", "--project", "P", "--out", str(out), write(tmp_path, L2_MACRO)], env)
    assert r.returncode == 0, r.stdout + r.stderr
    sent = [json.loads(x)["step"] for x in (out / "steps.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [s["do"] for s in sent] == ["press", "press", "call", "call"]
    assert sent[2]["args"] == ["100"]


def test_promote_keeps_press_and_call_fields(tmp_path, env):
    run_dir = tmp_path / "s3"
    run_dir.mkdir()
    lines = [
        {"step": {"run": "r", "id": 1, "do": "press", "key": "space", "hold_s": 0.2}, "result": {"status": "pass"}},
        {"step": {"run": "r", "id": 2, "do": "call", "type": "G", "method": "Gold", "text": "0"},
         "result": {"status": "pass", "value": "0"}},
    ]
    (run_dir / "steps.jsonl").write_text("\n".join(json.dumps(x) for x in lines), encoding="utf-8")
    dest = tmp_path / "TC.json"
    assert run(["promote", str(run_dir), "--tc", "TC", "--scene", "Shop", "--to", str(dest)], env).returncode == 0
    steps = json.loads(dest.read_text(encoding="utf-8"))["steps"]
    assert steps[0] == {"id": 1, "do": "press", "key": "space", "hold_s": 0.2}
    assert steps[1]["method"] == "Gold" and steps[1]["text"] == "0"
