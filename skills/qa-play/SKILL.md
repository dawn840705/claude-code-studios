---
name: qa-play
description: "Let the agent play a Unity game in Editor Play mode and check one test case through the in-game bridge (templates/unity/agent-qa + scripts/agent_qa.py): read the UI, click, press keys, call marked game functions, verify expected state, keep evidence, and turn a passing run into a replay that CI runs without an LLM. Use when an acceptance criterion can only be confirmed by playing (Integration/UI stories), or when the user says 'play-test this TC', '에이전트 QA', '플레이해서 확인해'. Not for logic a unit test can cover, human playtest notes (/playtest-report) or the build gate (/smoke-check)."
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
macro has no oracle (`expect`, `wait_until`, or `call` with `text`) — a replay without
one proves nothing.

## Phase 1 — Preflight

Run every check before touching the game. Each miss is **BLOCKED** with its fix.

1. **Game track.** This is a game-pack skill. On a product project, stop.
2. **hera.** `hera-agent-unity --help` must answer. Missing → BLOCKED.
3. **Bridge installed.** `Packages/com.ccs.agent-qa/package.json` exists in the project.
   If not, offer to install it — ask before writing anything into the project:
   - copy `templates/unity/agent-qa/` to `Packages/com.ccs.agent-qa/`
   - add `AGENT_QA` to the Standalone scripting define symbols (release builds must not have it)
   - add `"testables": ["com.ccs.agent-qa"]` to `Packages/manifest.json` (otherwise the replay tests are invisible)
   - **split runtime** (`production/runtime.txt` = `split`): `Packages/**` and `ProjectSettings/**`
     are Codex's paths. Hand the install to Codex (`scripts/cli_agent.py codex --write …`,
     `rules/runtime-modes.md`) and verify its diff; do not write them yourself.
4. **Compiled.** `hera-agent-unity console --type error` is empty, then one probe:
   `python scripts/agent_qa.py step --project <p> '{"do":"snapshot"}'`. Exit 3 here means
   the define is missing, the editor is blocked, or there is a compile error — say which.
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
  or, for state the UI does not show, a `[AgentQa.Callable]` game method whose return
  value is compared with `text` (`call … "text":"0"`).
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

`click` reaches UI only (RectTransform under a Canvas). Two more ways in:

- **`press`** — a key through the Input System: `{"do":"press","key":"space"}`, with
  `hold_s` (≤ 10) for a held key. Key names are Input System control names (`space`,
  `enter`, `a`, `leftArrow`, `<Keyboard>/escape`). The bridge focuses the Game view first —
  with the Scene view focused, keys are dropped — and answers exit 3 if it cannot. `pass`
  means the key went in, not that the game reacted: follow it with `expect`/`wait_until`.
  A `note: PlayerInput … not paired` in the answer explains a press the game ignored.
  Projects on the old Input Manager only get exit 3 — say so.
- **`call`** — a game method the game marked `[AgentQa.Callable]`:
  static `{"do":"call","type":"Game.Cheats","method":"SetGold","args":["100"]}` or
  instance `{"do":"call","target":"Player","component":"PlayerState","method":"Hp","text":"3"}`.
  Args are strings converted to the parameter types. Use it to reach a precondition
  (gold 100) or to read state the UI does not show. An unmarked method is exit 3 by design:
  **ask the user to mark it** — do not route around it with free C#. A method that throws is
  a `fail` (a finding about the game).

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
