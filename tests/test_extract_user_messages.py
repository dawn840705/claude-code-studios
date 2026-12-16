"""Tests for scripts/extract_user_messages.py (/guideline-harness step 1).

What matters: only words the user typed reach the rule judge. Tool results,
relays, system reminders and pasted text must not — a pasted document or a
relayed message read as the user's rule is how a harness writes rules nobody
gave. Exit 1 on "nothing new" lets the scheduled run stop before any LLM work.
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import extract_user_messages as x  # noqa: E402


def write_log(d, lines):
    p = d / "s1.jsonl"
    p.write_text("\n".join(json.dumps(o, ensure_ascii=False) for o in lines) + "\n", encoding="utf-8")


def test_extracts_only_typed_words(tmp_path):
    proj = tmp_path / "proj"; proj.mkdir()
    write_log(proj, [
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "덱을 고쳤어요."}]}},
        {"type": "user", "timestamp": "2026-12-16T01:00:00Z", "message": {"content": "앞으로 덱은 묻지 말고 바로 올려"}},
        {"type": "user", "timestamp": "2026-12-16T01:01:00Z", "message": {"content": "<system-reminder>x</system-reminder>"}},
        {"type": "user", "timestamp": "2026-12-16T01:02:00Z", "message": {"content": [{"type": "tool_result", "content": "ok"}]}},
        {"type": "user", "timestamp": "2026-12-16T01:03:00Z", "message": {"content": "<pasted_content id=a>남의 글</pasted_content> 이거 요약"}},
        {"type": "user", "timestamp": "2026-12-16T01:04:00Z", "isMeta": True, "message": {"content": "meta"}},
    ])
    out, state = tmp_path / "out.md", tmp_path / "st" / "state.json"
    rc = x.main(["--out", str(out), "--state", str(state), "--project-dir", str(proj), "--commit-state"])
    text = out.read_text(encoding="utf-8")
    assert rc == 0
    assert "바로 올려" in text and "덱을 고쳤어요" in text
    assert "남의 글" not in text and "(붙여넣기 생략)" in text
    assert "meta" not in text and "system-reminder" not in text
    assert json.loads(state.read_text(encoding="utf-8"))["last_ts"] == "2026-12-16T01:03:00Z"
    # second run: nothing new → exit 1
    assert x.main(["--out", str(out), "--state", str(state), "--project-dir", str(proj)]) == 1


def test_missing_transcripts_is_could_not_run(tmp_path):
    assert x.main(["--out", str(tmp_path / "o.md"), "--project-dir", str(tmp_path / "nope")]) == 3


def test_log_line_is_utf8(tmp_path):
    log = tmp_path / "log.md"
    assert x.main(["--log", str(log), "--log-line", "## [2026-12-14] 발언 13건 → 반영 3"]) == 0
    assert log.read_text(encoding="utf-8") == "## [2026-12-14] 발언 13건 → 반영 3\n"


def test_project_dir_naming():
    assert x.project_dir_for("C:\\Projects\\Lectures").endswith(os.path.join("projects", "C--Projects-Lectures"))
