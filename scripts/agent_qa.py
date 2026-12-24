#!/usr/bin/env python3
"""Agent-play QA driver — talks to the in-game bridge (AgentQa.Bridge.Handle) through hera.

The game side is `templates/unity/agent-qa/` (copied into the project as
`Packages/com.ccs.agent-qa/`, compiled only under the AGENT_QA define). This script
never decides by reading prose: the bridge evaluates each `expect` against live
game state and returns pass/fail; the agent's own opinion is not a verdict.

Subcommands:
    step    one step against the running game     0 pass · 1 pending · 2 fail · 3 could not run
    run     replay a saved macro, write a run dir 0 all pass · 2 a step failed · 3 could not run
    check   validate a macro file (no Unity)      0 ok · 1 no expect/wait_until · 2 invalid
    promote turn a logged session into a macro    0 written · 2 nothing replayable

Examples:
    python scripts/agent_qa.py step --project C:/Proj '{"do":"snapshot"}'
    python scripts/agent_qa.py step --project C:/Proj --log production/qa/agent-runs/2026-11-27-TC-shop-01 \
        '{"run":"r1","id":3,"do":"click","target":"Canvas/Shop/BuyBtn"}'
    python scripts/agent_qa.py promote production/qa/agent-runs/2026-11-27-TC-shop-01 \
        --tc TC-shop-01 --scene Shop --to tests/agent-qa/TC-shop-01.json
    python scripts/agent_qa.py run --project C:/Proj tests/agent-qa/TC-shop-01.json \
        --out production/qa/agent-runs/2026-11-28-TC-shop-01-replay

`step` needs the game in Play mode (`hera-agent-unity editor play --wait`). `run`
restarts Play mode itself (stop + play) so each replay starts clean; the editor must
have the macro's scene open.
`exec` is approval-gated in hera; this script passes `--yes` because the only code
it ever sends is the fixed `AgentQa.Bridge.Handle(<json>)` call — never free C#.
Before each `press` it also asks hera to focus the Game view (keys are dropped otherwise).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from console_encoding import force_utf8  # noqa: E402
from gate_report import build, emit  # noqa: E402

SENTINEL = "__AGENT_QA_OK__"
VERBS = {"snapshot", "click", "press", "call", "expect", "wait_until", "checkpoint"}
STEP_KEYS = {"id", "do", "target", "text", "match", "absent", "state", "timeout_s", "name",
             "key", "hold_s", "component", "method", "args"}
NEEDS_TARGET = {"click", "expect", "wait_until"}
# Each key belongs to the verbs listed; anywhere else it is a mistake the bridge would ignore.
ONLY_FOR = {"key": {"press"}, "hold_s": {"press"}, "component": {"call"}, "method": {"call"},
            "args": {"call"}, "timeout_s": {"wait_until"}, "text": {"expect", "wait_until", "call"},
            "match": {"expect", "wait_until", "call"}, "state": {"expect", "wait_until"},
            "absent": {"expect", "wait_until"}}
KEY_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9]*(\+[A-Za-z][A-Za-z0-9]*)*$")
MAX_STEPS, MAX_WAIT_S, MAX_TOTAL_S, DEFAULT_WAIT_S = 200, 30.0, 300.0, 10.0
MAX_HOLD_S = 5.0
POLL_S, EXEC_TIMEOUT_S = 0.25, 60
EXIT_BY_STATUS = {"pass": 0, "pending": 1, "fail": 2, "error": 3}


class CannotRun(Exception):
    """The bridge did not answer — no verdict exists (exit 3)."""


# ---------------------------------------------------------------- transport

def hera_command() -> list[str]:
    exe = os.environ.get("AGENT_QA_HERA", "hera-agent-unity")
    if exe.endswith(".py"):  # test stub
        return [sys.executable, exe]
    found = shutil.which(exe)
    if not found:
        raise CannotRun(f"{exe} not found on PATH")
    return [found]


def csharp_call(step: dict) -> str:
    payload = json.dumps(step, ensure_ascii=False).replace('"', '""')
    return f'return AgentQa.Bridge.Handle(@"{payload}");'


def restart_play(project: str) -> None:
    """Stop and re-enter Play mode so a replay never inherits the last run's state."""
    for verb in ("stop", "play"):
        cmd = hera_command() + ["--project", project, "editor", verb, "--wait"]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                                  timeout=EXEC_TIMEOUT_S, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            raise CannotRun(f"hera editor {verb} timed out")
        if proc.returncode != 0:
            raise CannotRun(f"hera editor {verb} failed: {(proc.stdout + proc.stderr).strip()[:300]}")


def focus_game_view(project: str) -> None:
    """Keys reach the game only while the Game view has focus (spike 2026-11-27).
    Best effort: the bridge checks focus itself and answers error if it is still wrong."""
    cmd = hera_command() + ["--project", project, "manage_editor", "focus", "--type", "GameView"]
    try:
        subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       timeout=EXEC_TIMEOUT_S, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        pass


def call_bridge(project: str, step: dict) -> dict:
    if step.get("do") == "press":
        focus_game_view(project)
    cmd = hera_command() + ["--project", project, "exec", "--yes"]
    try:
        proc = subprocess.run(cmd, input=csharp_call(step), capture_output=True,
                              text=True, encoding="utf-8", timeout=EXEC_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        raise CannotRun(f"hera exec timed out after {EXEC_TIMEOUT_S}s")
    out = proc.stdout.strip()
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        data = None
    # No sentinel = the bridge did not run (blocked editor, missing define, compile error).
    if not isinstance(data, dict) or data.get("sentinel") != SENTINEL:
        hint = (out or proc.stderr.strip())[:300]
        raise CannotRun(f"no bridge answer (is the AGENT_QA define set and the editor playing?): {hint}")
    check_project(project, data.get("project"))
    return data


_warned_no_project = False


def same_path(a: str, b: str) -> bool:
    norm = lambda p: os.path.normcase(os.path.normpath(os.path.abspath(p)))
    return norm(a) == norm(b)


def check_project(expected: str, answered) -> None:
    """With several editors open, a call can land in another project's editor (ZZZ #427)."""
    global _warned_no_project
    if not answered:
        if not _warned_no_project:
            print("warning: bridge does not report its project (old copy) — cannot confirm the editor "
                  "is this project's; recopy templates/unity/agent-qa/", file=sys.stderr)
            _warned_no_project = True
        return
    if not same_path(expected, answered):
        raise CannotRun(f"the editor that answered is {answered!r}, not --project {expected!r} — "
                        "another project's editor took the call; nothing more is sent")


# ---------------------------------------------------------------- validation

def validate(macro) -> tuple[list[str], list[str]]:
    """Returns (errors, warnings). Errors make the file unusable."""
    errors: list[str] = []
    if not isinstance(macro, dict):
        return ["top level must be an object"], []
    unknown = set(macro) - {"tc", "scene", "steps"}
    if unknown:
        errors.append(f"unknown top-level keys: {sorted(unknown)}")
    if not isinstance(macro.get("tc"), str) or not macro.get("tc"):
        errors.append("'tc' (test case id) is required")
    # Every replay reloads its scene; without one, state leaks from the previous run.
    if not isinstance(macro.get("scene"), str) or not macro.get("scene"):
        errors.append("'scene' is required (each replay starts by loading it fresh)")
    steps = macro.get("steps")
    if not isinstance(steps, list) or not steps:
        return errors + ["'steps' must be a non-empty list"], []
    if len(steps) > MAX_STEPS:
        errors.append(f"{len(steps)} steps > limit {MAX_STEPS}")

    seen, total_wait, has_oracle = set(), 0.0, False
    for i, s in enumerate(steps, 1):
        where = f"step {i}"
        if not isinstance(s, dict):
            errors.append(f"{where}: must be an object")
            continue
        verb = s.get("do")
        if verb not in VERBS:
            errors.append(f"{where}: unknown verb {verb!r}; allowed {sorted(VERBS)}")
        bad = set(s) - STEP_KEYS
        if bad:
            errors.append(f"{where}: unknown keys {sorted(bad)}")
        sid = s.get("id")
        if not isinstance(sid, int) or sid <= 0 or sid in seen:
            errors.append(f"{where}: 'id' must be a unique positive integer")
        seen.add(sid)
        if verb in NEEDS_TARGET and not s.get("target"):
            errors.append(f"{where}: '{verb}' needs 'target'")
        if s.get("match") not in (None, "equals", "contains"):
            errors.append(f"{where}: match must be 'equals' or 'contains'")
        if s.get("state") not in (None, "interactable", "not_interactable"):
            errors.append(f"{where}: state must be 'interactable' or 'not_interactable'")
        for k in sorted(set(s) & set(ONLY_FOR)):
            if verb not in ONLY_FOR[k]:
                errors.append(f"{where}: {k} is only for {'/'.join(sorted(ONLY_FOR[k]))}")
        if verb == "press":
            if not isinstance(s.get("key"), str) or not KEY_NAME.match(s["key"]):
                errors.append(f"{where}: press needs 'key' — Input System key names, '+' for a chord "
                              "(space, enter, leftArrow, a, digit1, leftCtrl+s)")
            hold = s.get("hold_s", 0.1)
            if isinstance(hold, bool) or not isinstance(hold, (int, float)) or not 0 < hold <= MAX_HOLD_S:
                errors.append(f"{where}: hold_s must be in (0, {MAX_HOLD_S:g}]")
            if "target" in s:
                errors.append(f"{where}: press goes to the focused game, not a target — drop 'target'")
        if verb == "call":
            for k in ("component", "method"):
                if not isinstance(s.get(k), str) or not s.get(k):
                    errors.append(f"{where}: call needs '{k}'")
            # The bridge reads args as strings (JsonUtility string[]); a bare 10 would not arrive.
            if "args" in s and (not isinstance(s["args"], list) or not all(isinstance(x, str) for x in s["args"])):
                errors.append(f"{where}: args must be a list of strings, e.g. [\"100\"]")
        if verb == "checkpoint" and not s.get("name"):
            errors.append(f"{where}: checkpoint needs 'name'")
        if verb == "wait_until":
            t = s.get("timeout_s", DEFAULT_WAIT_S)
            if not isinstance(t, (int, float)) or not 0 < t <= MAX_WAIT_S:
                errors.append(f"{where}: timeout_s must be in (0, {MAX_WAIT_S:g}]")
            else:
                total_wait += t
        if verb in ("expect", "wait_until") or (verb == "call" and "text" in s):
            has_oracle = True
    if total_wait > MAX_TOTAL_S:
        errors.append(f"waits add up to {total_wait:g}s > {MAX_TOTAL_S:g}s")
    warnings = [] if has_oracle else ["no expect/wait_until/call with text — a replay of this proves nothing"]
    return errors, warnings


def load_json(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------- commands

def cmd_step(a) -> int:
    try:
        step = json.loads(a.step)
    except json.JSONDecodeError as e:
        print(f"bad step json: {e}", file=sys.stderr)
        return 3
    try:
        result = call_bridge(a.project, step)
    except CannotRun as e:
        print(f"CANNOT_RUN: {e}", file=sys.stderr)
        return 3
    if a.log:
        os.makedirs(a.log, exist_ok=True)
        with open(os.path.join(a.log, "steps.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"step": step, "result": result}, ensure_ascii=False) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return EXIT_BY_STATUS.get(result.get("status"), 3)


def cmd_check(a) -> int:
    try:
        macro = load_json(a.macro)
    except (OSError, json.JSONDecodeError) as e:
        errors, warnings = [f"cannot read: {e}"], []
    else:
        errors, warnings = validate(macro)
    code = 2 if errors else (1 if warnings else 0)
    report = build("agent_qa.check", code, reason=f"{len(errors)} error(s), {len(warnings)} warning(s)",
                   evidence=[{"error": e} for e in errors] + [{"warning": w} for w in warnings])
    emit(report)
    return code


def cmd_run(a) -> int:
    os.makedirs(a.out, exist_ok=True)
    # Unique per invocation: the bridge caches by request, and rerunning into the same
    # folder must never be answered from an earlier run's cache.
    run_id = f"{os.path.basename(os.path.normpath(a.out))}-{os.urandom(4).hex()}"
    log_path = os.path.join(a.out, "steps.jsonl")
    evidence: list[dict] = []

    def finish(code: int, reason: str, tc: str | None = None) -> int:
        report = build("agent_qa.run", code, reason=reason, evidence=evidence)
        report["tc"], report["run"] = tc, run_id
        with open(os.path.join(a.out, "result.json"), "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        emit(report)
        return code

    try:
        macro = load_json(a.macro)
    except (OSError, json.JSONDecodeError) as e:
        return finish(3, f"cannot read macro: {e}")
    errors, warnings = validate(macro)
    if errors or warnings:
        evidence.extend({"error": e} for e in errors + warnings)
        return finish(3, "macro is invalid or has no oracle — run `check` first")
    tc = macro["tc"]

    started = time.monotonic()
    try:
        if not a.keep_state:
            restart_play(a.project)
        probe = call_bridge(a.project, {"do": "snapshot"})
        if not probe.get("playing"):
            return finish(3, "the editor is not in Play mode (hera-agent-unity editor play --wait)", tc)
        if probe.get("scene") != macro["scene"]:
            return finish(3, f"active scene is {probe.get('scene')!r}, macro needs {macro['scene']!r} — "
                             "open that scene in the editor before running", tc)

        with open(log_path, "w", encoding="utf-8") as log:
            for raw in macro["steps"]:
                step = dict(raw, run=run_id)
                if step["do"] == "checkpoint":
                    step["path"] = os.path.abspath(os.path.join(a.out, f"checkpoint-{step['name']}.png"))
                limit = (min(float(step.get("timeout_s", DEFAULT_WAIT_S)), MAX_WAIT_S)
                         if step["do"] == "wait_until" else 0.0)
                wait_start = time.monotonic()
                result = call_bridge(a.project, step)
                while result["status"] == "pending" and time.monotonic() - wait_start < limit:
                    time.sleep(POLL_S)
                    result = call_bridge(a.project, dict(step, id=0))  # id 0: polls are not cached
                log.write(json.dumps({"step": raw, "result": result}, ensure_ascii=False) + "\n")
                if time.monotonic() - started > MAX_TOTAL_S:
                    return finish(3, f"over the {MAX_TOTAL_S:g}s run budget", tc)

                status = result["status"]
                if status == "pending":
                    status = "fail"
                    result["detail"] = f"timed out after {limit:g}s: {result.get('detail')}"
                if status == "error":
                    evidence.append({"step": raw["id"], "error": result.get("detail")})
                    return finish(3, f"step {raw['id']} could not run: {result.get('detail')}", tc)
                if status == "fail":
                    item = {"step": raw["id"], "do": raw["do"], "target": raw.get("target"),
                            "detail": result.get("detail")}
                    # The verdict is already FAIL; losing the evidence must not turn it into BLOCKED.
                    try:
                        shot = os.path.abspath(os.path.join(a.out, "fail-01.png"))
                        call_bridge(a.project, {"do": "checkpoint", "name": "fail", "path": shot})
                        item["screenshot"] = shot
                        snap = call_bridge(a.project, {"do": "snapshot"})
                        log.write(json.dumps({"step": {"do": "snapshot"}, "result": snap}, ensure_ascii=False) + "\n")
                    except CannotRun as e:
                        item["evidence_error"] = str(e)
                    evidence.append(item)
                    return finish(2, f"step {raw['id']} failed: {result.get('detail')}", tc)
    except CannotRun as e:
        return finish(3, str(e), tc)
    return finish(0, f"{len(macro['steps'])} step(s) passed", tc)


def cmd_promote(a) -> int:
    """Keep the actions and checks that passed, in order; drop observations and dead ends."""
    path = os.path.join(a.run_dir, "steps.jsonl")
    steps: list[dict] = []
    seen: set = set()
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                entry = json.loads(line)
                s, r = entry.get("step", {}), entry.get("result", {})
                if s.get("do") in ("snapshot", None) or r.get("status") != "pass":
                    continue
                # A resent command (same run + id) was executed once; replay it once.
                key = (s.get("run"), s.get("id"))
                if s.get("run") and key in seen:
                    continue
                seen.add(key)
                kept = {k: v for k, v in s.items() if k in STEP_KEYS}
                kept["id"] = len(steps) + 1
                steps.append(kept)
    except (OSError, json.JSONDecodeError) as e:
        print(f"cannot read {path}: {e}", file=sys.stderr)
        return 2
    macro = {"tc": a.tc, "scene": a.scene, "steps": steps}
    errors, warnings = validate(macro)
    if errors or warnings:
        for m in errors + warnings:
            print(m, file=sys.stderr)
        return 2
    os.makedirs(os.path.dirname(os.path.abspath(a.to)), exist_ok=True)
    with open(a.to, "w", encoding="utf-8") as f:
        json.dump(macro, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"wrote {a.to} ({len(steps)} steps)")
    return 0


def main(argv: list[str] | None = None) -> int:
    force_utf8()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("step", help="send one step to the running game")
    s.add_argument("--project", required=True)
    s.add_argument("--log", help="run dir; appends the step and its result to steps.jsonl")
    s.add_argument("step", help="step as JSON")
    s.set_defaults(fn=cmd_step)

    c = sub.add_parser("check", help="validate a macro file")
    c.add_argument("macro")
    c.set_defaults(fn=cmd_check)

    r = sub.add_parser("run", help="replay a macro against the running game")
    r.add_argument("--project", required=True)
    r.add_argument("--out", required=True, help="run dir for result.json, steps.jsonl, screenshots")
    r.add_argument("--keep-state", action="store_true",
                   help="do not restart Play mode first (default: restart for a clean state)")
    r.add_argument("macro")
    r.set_defaults(fn=cmd_run)

    m = sub.add_parser("promote", help="turn a logged run into a macro")
    m.add_argument("run_dir")
    m.add_argument("--tc", required=True)
    m.add_argument("--scene", required=True)
    m.add_argument("--to", required=True)
    m.set_defaults(fn=cmd_promote)

    a = p.parse_args(argv)
    try:
        return a.fn(a)
    except Exception as e:  # an unexpected crash is "could not run", never exit 1 (= warning)
        print(f"CANNOT_RUN: {type(e).__name__}: {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
