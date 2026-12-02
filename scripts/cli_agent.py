#!/usr/bin/env python3
"""CLI 하위 에이전트 실행기 — Codex · Antigravity 를 같은 계약으로 부른다.

규칙: `rules/runtime-modes.md` § CLI subagents. 이 스크립트는 **판정하지 않는다** —
결과물의 내용이 맞는지는 부른 쪽(Claude)이 diff·게이트로 확인한다. 여기서 정하는
것은 «돌았는가» 하나뿐이다.

막는 사고:
  - stdin 을 열어 두면 Codex 가 입력을 기다리며 멈춘다 (2026-09-23, 15분 손실)
    → 항상 stdin = DEVNULL
  - 모델을 안 넘기면 모든 일이 기본 모델로 돈다 → --model 필수
  - 멈춘 호출을 «아무 말 없음 = 성공» 으로 읽는다 → 시간 제한 + 빈 결과는 exit 3

역할은 고정이다 (사장님 2026-11-27):
  codex — 구현·이미지 생성. --write 일 때만 쓰기 권한 (workspace-write).
  agy   — 리뷰·읽기 전용. 항상 plan 모드. 쓰기 옵션이 없다.

사용 예:
    python scripts/cli_agent.py codex --model gpt-6-sol --effort medium \
        --cwd C:/Projects/StarDiver --out run/last.md --write "<prompt>"
    python scripts/cli_agent.py agy --model gemini-4-hydrogen-high \
        --cwd . --out review.md "<prompt>"

Exit code (docs/deterministic-gates.md 계약):
    0 — CLI 가 정상 종료했고 결과 파일이 비어 있지 않다
    3 — 실행 불가: 인자 오류, CLI 없음·실행 실패, 시간 초과, 비정상 종료, 빈 결과
        — **판정 없음**
    (1·2 는 쓰지 않는다. 내용의 좋고 나쁨은 이 스크립트가 정하지 않는다. argparse 의
    기본 exit 2 도 3 으로 바꾼다 — 2 는 계약상 «중단 판정» 이라 오독된다.)
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from console_encoding import force_utf8  # noqa: E402

DEFAULT_TIMEOUT_S = {"codex": 1800, "agy": 600}
EXIT_OK, EXIT_CANNOT_RUN = 0, 3


def build_command(tool: str, binary: str, a: argparse.Namespace) -> list[str]:
    if tool == "codex":
        cmd = [binary, "exec", "-C", a.cwd, "-m", a.model,
               "-s", "workspace-write" if a.write else "read-only",
               "--skip-git-repo-check", "-o", a.out]
        if a.effort:
            cmd += ["-c", f"model_reasoning_effort={a.effort}"]
        return cmd + [a.prompt]
    cmd = [binary, "-p", a.prompt, "--model", a.model,
           "--mode", "plan", "--output-format", "json"]
    if a.effort:
        cmd += ["--effort", a.effort]
    return cmd


def kill_tree(proc: subprocess.Popen) -> None:
    # npm 의 codex 는 .cmd → node → codex.exe 로 뜬다. 바로 아래 자식만 죽이면
    # 손자가 남아 파이프를 쥐고, 시간 제한이 손자가 끝날 때까지 늘어난다.
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                       capture_output=True)
    else:
        import signal
        os.killpg(proc.pid, signal.SIGKILL)
    proc.communicate()


def fail(msg: str) -> int:
    print(f"[cli_agent] exit 3 — {msg}", file=sys.stderr)
    return EXIT_CANNOT_RUN


def main(argv: list[str] | None = None) -> int:
    force_utf8()
    p = argparse.ArgumentParser(description="Codex / Antigravity CLI 하위 에이전트 실행기")
    p.add_argument("tool", choices=["codex", "agy"])
    p.add_argument("prompt")
    p.add_argument("--model", required=True)
    p.add_argument("--effort")
    p.add_argument("--cwd", default=".")
    p.add_argument("--out", required=True, help="최종 응답을 쓸 파일")
    p.add_argument("--timeout", type=int)
    p.add_argument("--write", action="store_true", help="codex 전용: 쓰기 권한")
    try:
        a = p.parse_args(argv)
    except SystemExit as e:
        if e.code in (0, None):  # --help
            raise
        return fail("인자 오류 — 위 usage 를 볼 것")

    if a.write and a.tool == "agy":
        return fail("agy 는 리뷰·읽기 전용이다 (--write 불가). 구현은 codex 로.")
    if not os.path.isdir(a.cwd):
        return fail(f"작업 폴더가 없다: {a.cwd}")
    binary = shutil.which(a.tool)
    if not binary:
        return fail(f"`{a.tool}` 를 PATH 에서 찾지 못했다")
    a.out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    if os.path.exists(a.out):
        os.remove(a.out)  # 지난 실행의 결과를 이번 성공으로 읽지 않게

    timeout = a.timeout or DEFAULT_TIMEOUT_S[a.tool]
    try:
        proc = subprocess.Popen(build_command(a.tool, binary, a), cwd=a.cwd,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, encoding="utf-8",
                                errors="replace", start_new_session=os.name != "nt")
    except OSError as e:
        return fail(f"`{binary}` 를 실행하지 못했다: {e}")
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_tree(proc)
        return fail(f"{timeout}초 안에 끝나지 않았다 — 로그를 읽고 원인을 찾을 것")
    if proc.returncode != 0:
        return fail(f"{a.tool} 가 exit {proc.returncode} 로 끝났다: {stderr.strip()[-500:]}")

    if a.tool == "agy":
        try:
            data = json.loads(stdout)
        except json.JSONDecodeError:
            return fail("agy 출력이 JSON 이 아니다")
        if not isinstance(data, dict):
            return fail("agy 출력이 JSON 객체가 아니다")
        if data.get("status") != "SUCCESS":
            return fail(f"agy status = {data.get('status')!r}")
        if not data.get("response") and data.get("denied_actions"):
            # 헤드리스라 권한을 못 물어 도구가 거부되면 SUCCESS + 빈 응답이 온다
            denied = [d.get("display_name") or d.get("action") for d in data["denied_actions"]]
            return fail(f"agy 가 권한 거부로 답을 못 냈다: {denied} — "
                        "프롬프트에 «터미널 명령 말고 파일 읽기 도구만 쓸 것» 을 넣을 것")
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(data.get("response") or "")

    if not os.path.exists(a.out) or os.path.getsize(a.out) == 0:
        return fail("결과 파일이 비어 있다 — 실행이 끝까지 가지 않았다")
    print(f"[cli_agent] exit 0 — {a.tool} ({a.model}) 결과: {a.out}")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
