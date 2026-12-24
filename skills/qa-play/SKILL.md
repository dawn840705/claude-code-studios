---
name: qa-play
description: "Agent plays a Unity game through the in-game bridge (UI clicks, key presses, marked game methods) to check one test case and saves a replay CI can run. Use when a criterion can only be confirmed by playing ('에이전트 QA'). Not for unit-testable logic."
argument-hint: "<TC id | story path> [--project <unity project path>] [--replay]"
user-invocable: true
allowed-tools: Read, Glob, Grep, Bash, Write, Edit, AskUserQuestion
---

# Agent Play QA

The agent plays the game the way a tester would — looks at the screen state, clicks,
waits — but **it never grades its own work**. Every pass or fail comes from the
in-game bridge checking live game state against an `expect` step. What the agent
says about a run is commentary; the exit code of `scripts/agent_qa.py` is the verdict.

Three pieces, one contract:

| Piece | Where | Job |
|---|---|---|
| Bridge | `templates/unity/agent-qa/` → project `Packages/com.ccs.agent-qa/` | `AgentQa.Bridge.Handle(json)`: snapshot · click · press · call · expect · wait_until · checkpoint |
| Driver | `scripts/agent_qa.py` | sends steps through `hera-agent-unity exec`; `step` · `run` · `check` · `promote` |
| Replay runner | `Packages/com.ccs.agent-qa/Tests/ReplayTests.cs` | PlayMode test that replays `tests/agent-qa/*.json`, no LLM |

**Exit codes** (`docs/deterministic-gates.md`):

| `agent_qa.py run` | Meaning | Report |
|---|---|---|
| `0` | every step passed, every `expect` held | **PASS** (still needs a human review before it counts as story evidence) |
| `2` | a step failed — wrong text, not found, covered by another UI, not interactable, wait timed out | **FAIL** |
| `3` | could not run — no hera, no bridge answer, not playing, wrong scene, invalid macro | **BLOCKED** — no verdict exists; never read this as a pass |

`step` adds `1` = pending (a `wait_until` not yet true). `check` returns `1` when a
macro has no `expect`/`wait_until`/`call` with `text` — a replay without an oracle proves nothing.

## Phase 1 — Preflight

Run every check before touching the game. Each miss is **BLOCKED** with its fix.

1. **Game track.** This is a game-pack skill. On a product project, stop.
2. **hera.** `hera-agent-unity --help` must answer. Missing → BLOCKED.
3. **Bridge installed.** `Packages/com.ccs.agent-qa/package.json` exists in the project.
   If not, offer to install it — ask before writing anything into the project:
   - copy `templates/unity/agent-qa/` to `Packages/com.ccs.agent-qa/`
   - add `AGENT_QA` to the Standalone scripting define symbols (release builds must not have it)
   - add `"testables": ["com.ccs.agent-qa"]` to `Packages/manifest.json` (otherwise the replay tests are invisible)
   - **split runtime** (`production/runtime.txt` = `split`): if its partition gives `Packages/**`
     or `ProjectSettings/**` to Codex (older partitions do), hand the install to Codex (`scripts/cli_agent.py codex --write …`,
     `rules/runtime-modes.md`) and verify its diff; do not write them yourself.
4. **Compiled.** `hera-agent-unity console --type error` is empty, then one probe:
   `python scripts/agent_qa.py step --project <p> '{"do":"snapshot"}'`. Exit 3 here means
   the define is missing, the editor is blocked, or there is a compile error — say which —
   or another project's editor answered (the driver compares the bridge's `project` with `--project`).
   If hera reports `blocked_by_dialog`, a modal is waiting for a click nobody will make: find the
   setting that raised it and pre-fill it before the editor opens next time
   (`docs/engine/unity-editor-bot-runs.md` § 무인 실행 전에 창을 띄우는 설정을 미리 채운다).
5. **Other work.** If another session or Codex is driving this project's editor, stop and
   ask. Entering Play mode under someone else's work breaks it.

`hera exec` is approval-gated; the driver passes `--yes` because the only code it sends is
the fixed `AgentQa.Bridge.Handle(<json>)` call. **Do not send any other C# through hera in
this skill.** Free-form `exec` is how a QA run quietly edits the game it is judging.

## Phase 2 — The test case

One run checks one test case. Test cases live in `production/qa/cases/TC-<slug>-<NN>.md`:

```markdown
---
id: TC-shop-01
source: production/epics/shop/story-004.md#AC2
scene: Shop
status: approved        # draft | approved | retired
---
- **Precondition**: gold 100, shop open
- **Steps**: buy the first item once
- **Expected**: gold shows 0 and the buy button is disabled
- **Oracle**: Canvas/HUD/Gold text == "0"; Canvas/Shop/BuyBtn state == not_interactable
```

- Run only `approved` cases. You may draft a case from a story acceptance criterion, but
  save it as `draft` and ask the user to approve it — the agent does not approve its own test.
- The **Oracle** line must name things the bridge can check: a path plus a `text`
  (`equals`/`contains`), a `state` (`interactable`/`not_interactable`), or `absent` —
  or, for state that is not on screen, a `[AgentQa.Callable]` method and its return
  value (`Player.Hp() == "10"`).
  `absent` also requires the parent path to exist, so a typo cannot pass it vacuously.
  If the expectation is a feeling ("the jump feels responsive"), it is not this skill's
  test: route it to `/playtest-report` and say so.

## Phase 3 — Play

1. Run dir: `production/qa/agent-runs/<YYYY-MM-DD>-<TC id>/`. Run id = that folder name.
2. Open the case's scene, then `hera-agent-unity editor play --wait`.
3. Loop, one step per call, always logging:
   ```
   python scripts/agent_qa.py step --project <p> --log <run dir> '{"run":"<run id>","id":<n>,"do":"snapshot"}'
   python scripts/agent_qa.py step --project <p> --log <run dir> '{"run":"<run id>","id":<n>,"do":"click","target":"Canvas/Shop/BuyBtn"}'
   ```
   - Decide the next step from the latest snapshot (paths, texts, interactable, rect).
   - Number steps `1, 2, 3…` within the run. If a call times out, **resend the same step
     unchanged** — the bridge returns the stored result instead of clicking twice. A
     `wait_until` that answered `pending` (exit 1) is never stored: resend it to look again.
   - End with the Oracle as `expect` / `wait_until` steps. Those answers are the verdict.
   - Take a `checkpoint` (`"name"` plus a `"path"` inside the run dir) when the Oracle is
     checked. `promote` drops `path`; replays write their own screenshots.
4. Budget: at most **40 steps and 10 minutes** per case. Over budget → stop, report
   **BLOCKED** ("could not reach the precondition"), and say where it got stuck.

`click` reaches UI only (RectTransform under a Canvas). For the rest:

- **`press`** — keyboard input: `{"do":"press","key":"space"}`, chords as `"leftCtrl+s"`,
  `hold_s` up to 5 (default 0.1). Names are Input System `Key` names. The answer only says
  the key went down; follow it with **`wait_until`**, not `expect` — the game reacts on a
  later frame. An `error` about Game view focus means the key would have been dropped:
  BLOCKED, not a game bug. New Input System only; gamepad and mouse are not covered.
- **`call`** — runs a game method marked `[AgentQa.Callable]` and nothing else:
  `{"do":"call","target":"Player","component":"Health","method":"Heal","args":["10"]}`, or a
  static one with no `target` and the full type name in `component`. Use it to set a
  precondition the UI cannot reach quickly, or with `text` to check a return value. A method
  that is not marked answers `error`: ask the user to mark it — do not reach for free C#.
  A `call` that sets up state counts as a step the human reviewer must see; name it in
  `review.md` so a shortcut past the real flow is visible.

## Phase 4 — Verdict and evidence

Map the run, not your impression of it:

- Every Oracle step `pass` → **PASS** (pending human review).
- An Oracle step `fail` → **FAIL**. Offer `/bug-report` with the logged steps as the
  reproduction and the failure screenshot as evidence.
- The Oracle could not be expressed as bridge checks → **CONCERNS**: human review required.
- Any exit 3 → **BLOCKED**.

Then propose `review.md` in the run dir and ask before writing it:

```markdown
# Review — <TC id> · <run id>
- Agent verdict: PASS | FAIL | CONCERNS | BLOCKED (exit <n>)
- Human verdict: 통과 | 실패 | 판단 불가        ← the user fills this
- Test case wrong: yes | no                      ← yes = fix the TC, not the game
- Notes:
```

`판단 불가` is not a pass: send the case back to `draft` and sharpen its Oracle.
"Test case wrong" is a TC defect, not a product bug — do not file it as a bug.
A run counts as story evidence (`/story-done`) only with a human `통과` in `review.md`.

## Phase 5 — Promote to a replay

Only after a human `통과`, and after asking before writing the macro and the one-line
entry in `tests/regression-suite.md`:

1. `python scripts/agent_qa.py promote <run dir> --tc <TC id> --scene <scene> --to tests/agent-qa/<TC id>.json`
   keeps the passed actions and checks in order and drops snapshots and dead ends.
2. `python scripts/agent_qa.py check tests/agent-qa/<TC id>.json` → must be `0`.
3. Prove it replays from a clean start:
   `python scripts/agent_qa.py run --project <p> --out production/qa/agent-runs/<date>-<TC id>-replay tests/agent-qa/<TC id>.json`
   (it restarts Play mode itself) → must be `0`. A replay that fails on a clean start is
   flaky or depends on state the macro did not set up; fix that before promoting.
4. Add the line to `tests/regression-suite.md`. A replay with no `expect`/`wait_until`
   is refused by `check`, `run` (exit 3) and the Unity runner alike.

From then on CI replays it with no LLM: the PlayMode test `AgentQa.ReplayTests` runs every
`tests/agent-qa/*.json`, and the Unity test runner's exit code is what `/smoke-check` reads.
The scene must be in Build Settings — each replay reloads it so state never leaks between cases.

## Next steps

- **FAIL** → `/bug-report` from the run dir, then `/bug-triage`.
- **PASS + human 통과** → Phase 5, then `/story-done` with the run dir as the evidence path.
- **CONCERNS / 판단 불가** → rewrite the case's Oracle, or move it to `/playtest-report`.
- **BLOCKED** → fix the named cause and rerun Phase 1.
- **Many runs to measure** (balance, progression) rather than one case to judge → run the bot in the editor without a build: `docs/engine/unity-editor-bot-runs.md`.
