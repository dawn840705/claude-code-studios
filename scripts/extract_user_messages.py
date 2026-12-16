"""대화 기록(Claude Code JSONL)에서 사용자가 직접 친 말만 뽑는다 — /guideline-harness 의 1단계.

출처: Lectures 프로젝트 «매일 17시 대화 기반 지침 반영» 하네스(2026-11-25~). 거기서
3주 동안 돌린 추출기를 프로젝트 경로에 묶이지 않게 옮겼다.

뽑는 것: type=user 이고 사람이 친 글(문자열 또는 text 블록). 작업 중에 끼어든 메시지
(tool_result 안 «The user sent a new message while you were working:»)도 뽑는다.
빼는 것: 도구 결과, 하위 에이전트·다른 세션 메시지, 시스템 알림, 스킬 본문, 예약 작업
프롬프트. 붙여넣기 블록은 내용 대신 «(붙여넣기 생략)» — 붙여넣은 글은 사용자의 말이 아니다.
각 메시지 앞에 바로 앞 assistant 글 끝 300자를 붙인다(무엇에 대한 답인지 알아야 규칙인지
일회성 지시인지 가른다).

종료 코드: 0 새 발언 있음 · 1 새 발언 없음(판단 단계를 건너뛴다) · 3 실행 못 함(기록 폴더 없음).

  python -I scripts/extract_user_messages.py --out <md> --state production/guideline-harness/state.json
      [--project-dir <~/.claude/projects/...>] [--since ISO] [--commit-state]
  python -I scripts/extract_user_messages.py --log <log.md> --log-line "<한 줄>"

`--log` 는 기록 한 줄을 UTF-8 로 덧붙인다. Lectures 12/14 회차는 셸 리다이렉트로 적다가
한국어가 «?» 로 깨졌다(Windows PowerShell 기본 인코딩). 기록은 이 옵션으로만 쓴다.

표준 라이브러리만 쓴다.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from datetime import datetime, timezone

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
from console_encoding import force_utf8  # noqa: E402

MID = re.compile(r"The user sent a new message while you were working:\s*(.*?)\s*(?:This is how Claude Code surfaces|$)", re.S)
SKIP_PREFIX = ("<task-notification", "<agent-message", "<system-reminder", "<command-", "<local-command",
               "Base directory for this skill", "Caveat:", "<side-sessions-event", "<ci-monitor-event",
               "<scheduled-task", "This is an automated run")


def project_dir_for(cwd: str) -> str:
    """Claude Code 가 프로젝트 기록을 두는 폴더: 경로의 영숫자 아닌 글자를 모두 '-' 로."""
    return os.path.join(os.path.expanduser("~"), ".claude", "projects", re.sub(r"[^A-Za-z0-9]", "-", cwd))


def clean(t: str) -> str:
    t = re.sub(r"<pasted_content[^>]*>.*?</pasted_content[^>]*>", "(붙여넣기 생략)", t, flags=re.S)
    t = re.sub(r"<system-reminder>.*?</system-reminder>", "", t, flags=re.S)
    t = re.sub(r"^\[Request interrupted by user[^\]]*\]\s*", "", t.strip())
    t = re.sub(r"\[Image[^\]]*\]", "(이미지)", t)
    return t.strip()


def human_text(o: dict) -> list[str]:
    c = o.get("message", {}).get("content")
    if isinstance(c, str):
        return [c]
    out = []
    for b in c if isinstance(c, list) else []:
        if not isinstance(b, dict):
            continue
        if b.get("type") == "text":
            out.append(b.get("text", ""))
        elif b.get("type") == "tool_result":
            cc = b.get("content")
            s = cc if isinstance(cc, str) else " ".join(x.get("text", "") for x in (cc or []) if isinstance(x, dict))
            out += ["[작업 중 끼어듦] " + m.group(1) for m in MID.finditer(s or "")]
    return out


def extract(proj: str, since: str) -> tuple[list[tuple], str]:
    since_dt = datetime.fromisoformat(since.replace("Z", "+00:00"))
    rows, max_ts = [], since
    for f in sorted(glob.glob(os.path.join(proj, "*.jsonl"))):
        if datetime.fromtimestamp(os.path.getmtime(f), timezone.utc) < since_dt:
            continue
        sid, title, last_asst = os.path.basename(f)[:8], "", ""
        with open(f, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                kind = o.get("type")
                if kind == "custom-title":
                    title = o.get("customTitle") or title
                elif kind == "assistant":
                    c = o.get("message", {}).get("content", [])
                    tx = " ".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text") if isinstance(c, list) else ""
                    if tx.strip():
                        last_asst = tx.strip()
                elif kind == "user":
                    ts = o.get("timestamp", "")
                    if not ts or ts <= since or o.get("isMeta"):
                        continue
                    for t in human_text(o):
                        if t.lstrip().startswith(SKIP_PREFIX) or "Another Claude session sent a message" in t:
                            continue
                        t = clean(t)
                        if t:
                            rows.append((ts, sid, title, t, last_asst[-300:]))
                            max_ts = max(max_ts, ts)
    rows.sort()
    return rows, max_ts


def main(argv: list[str] | None = None) -> int:
    force_utf8()
    ap = argparse.ArgumentParser(description="대화 기록에서 사용자가 직접 친 말만 뽑는다")
    ap.add_argument("--out")
    ap.add_argument("--state")
    ap.add_argument("--since")
    ap.add_argument("--project-dir")
    ap.add_argument("--commit-state", action="store_true", help="이번에 읽은 마지막 시각을 state 에 저장")
    ap.add_argument("--log")
    ap.add_argument("--log-line")
    a = ap.parse_args(argv)

    if a.log:
        if not a.log_line:
            ap.error("--log 에는 --log-line 이 필요하다")
        with open(a.log, "a", encoding="utf-8") as fh:
            fh.write(a.log_line.rstrip("\n") + "\n")
        return 0
    if not a.out:
        ap.error("--out 이 필요하다")

    proj = a.project_dir or project_dir_for(os.getcwd())
    if not os.path.isdir(proj):
        print(f"could not run: 대화 기록 폴더가 없다 — {proj} (--project-dir 로 지정)")
        return 3
    st = {}
    if a.state and os.path.exists(a.state):
        with open(a.state, encoding="utf-8") as fh:
            st = json.load(fh)
    since = a.since or st.get("last_ts") or "1970-01-01T00:00:00Z"
    rows, max_ts = extract(proj, since)

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as w:
        w.write(f"# 사용자 발언 추출 ({since} 이후, {len(rows)}건)\n\n")
        for ts, sid, title, t, ctx in rows:
            w.write(f"## {ts} · 세션 {sid} {title}\n\n- 직전 맥락(assistant 끝): {ctx!r}\n\n> " + t.replace("\n", "\n> ") + "\n\n")
    print("messages", len(rows), "max_ts", max_ts, "out", a.out)

    if a.commit_state and a.state:
        os.makedirs(os.path.dirname(os.path.abspath(a.state)), exist_ok=True)
        with open(a.state, "w", encoding="utf-8") as fh:
            json.dump({"last_ts": max_ts, "updated": datetime.now(timezone.utc).isoformat()}, fh, ensure_ascii=False, indent=1)
    return 0 if rows else 1


if __name__ == "__main__":
    sys.exit(main())
