# com.ccs.agent-qa — Agent QA Bridge

In-game half of `/qa-play` (`skills/qa-play/SKILL.md`). An agent drives the game
through one entry point, `AgentQa.Bridge.Handle(string json) → string json`, called
by `scripts/agent_qa.py` over `hera-agent-unity exec` during Editor Play mode. A
passing run is saved as steps in `tests/agent-qa/*.json`, and `AgentQa.ReplayTests`
replays them as PlayMode tests with no LLM.

## Install (per project)

1. Copy this folder to `<project>/Packages/com.ccs.agent-qa/`.
2. Player Settings → Scripting Define Symbols (Standalone): add `AGENT_QA`.
   Both assemblies use `defineConstraints`, so **without the define nothing compiles**
   — leave it out of release builds and the bridge is not in the player.
3. `Packages/manifest.json`: add `"testables": ["com.ccs.agent-qa"]`, or the replay
   tests do not appear in the Test Runner.
4. Add every scene a test case uses to Build Settings — each replay reloads its scene.
5. For `call`: mark the game methods a test may use with `[AgentQa.Callable]` (from the
   always-compiled `AgentQa.Attributes` assembly; `[Conditional("AGENT_QA")]` strips the
   mark from builds without the define). If the game code lives in its own asmdef, add
   `AgentQa.Attributes` to its references.

`press` needs `com.unity.inputsystem` and Active Input Handling = Input System or Both;
the runtime asmdef turns it on with a `versionDefines` entry, so projects without the
package still compile (and get an `error` answer for `press`). The real keyboard is used
when there is one, because `PlayerInput` is usually paired with it; a virtual `AgentQA`
keyboard is added only when there is none (batchmode CI).

In a `split` runtime project these paths belong to Codex (`rules/runtime-modes.md`).

## Steps

| `do` | Fields | Answer |
|---|---|---|
| `snapshot` | — | active UI: path, type, text, interactable, screen rect (max 60, sorted by path) |
| `click` | `target` | raycasts at the target's centre; `fail` if covered (`occluded_by`), not interactable, or not found |
| `press` | `key` (`space`, `<Keyboard>/enter`…), `hold_s`? ≤ 10 | focuses the Game view, holds the key at least 2 frames; `pass` = the key went in. `error` without the Input System or Game view focus |
| `call` | `method`, `type` (static) **or** `target` + `component` (instance), `args`? (strings), `text`?, `match`? | invokes a method marked `[AgentQa.Callable]`; `value` = return value; with `text` it is checked like `expect`. Unmarked → `error`, game throws → `fail` |
| `expect` | `target`, `text`?, `match`? (`equals`/`contains`), `state`? (`interactable`/`not_interactable`), `absent`? | `pass` / `fail` now; `absent` fails if the parent path is missing (typo guard) |
| `wait_until` | same as `expect`, `timeout_s` ≤ 30 | `pass` / `pending` — the caller polls |
| `checkpoint` | `path`, `name` | screenshot written at the end of the frame |

Every answer carries `"sentinel": "__AGENT_QA_OK__"`. No sentinel means the bridge did
not run — the driver reports exit 3, never a pass. A step with `run` + `id` is cached by
its whole request (last 64), so a resent command after a transport timeout is not executed
twice; `pending` answers are never cached, so a resent `wait_until` looks again.

`AgentQa.ReplayTests` fails when `tests/agent-qa/` holds no macros (zero tests would read as
green), when a macro has an unknown key (JsonUtility would silently drop it) or no oracle
(`expect`/`wait_until`/`call` with `text`), and after 310 s per macro.

## Verified (2026-11-27, Unity 6000.6.8f1, new Input System only, Built-in RP)

Snapshot, click, occlusion and not-interactable failures, `state` and `absent` checks (with the typo guard), idempotent resend (and re-evaluated `wait_until`), `wait_until`,
`checkpoint`, driver `run` (pass → 0, broken expectation → 2 with `fail-01.png`), and
`ReplayTests` (2 macros pass; a broken one fails with the step and reason; an unknown key fails).

Not yet verified in Unity (L2, written 2026-12-01): `press` (focus from the bridge, real
keyboard vs virtual, `PlayerInput` pairing, batchmode), `call`, URP (camera-less
Screen Space - Camera / World Space canvases fall back to `Camera.main`), TextMeshPro
(type found in any loaded assembly; disabled text — an input field's placeholder — is
skipped; `TMP_InputField`/`InputField` report their value). Gamepad input and 3D
(non-UI) click targets are not implemented.
