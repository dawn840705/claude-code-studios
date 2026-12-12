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
5. For `call`: mark each method the agent may run with `[AgentQa.Callable]`. The attribute
   lives in `AgentQa.Attributes`, which compiles without the define (Assembly-CSharp sees it;
   a game asmdef must reference it). `[Conditional("AGENT_QA")]` strips every use from builds
   without the define. Unmarked methods are not callable at all — keep cheats and setup
   helpers small and named for what they do (`SetGold`, `SkipTutorial`).

In a `split` runtime project, check `production/runtime.txt`: if its partition gives these paths to Codex, Codex installs them (`rules/runtime-modes.md`).

## Steps

| `do` | Fields | Answer |
|---|---|---|
| `snapshot` | — | active UI: path, type, text, interactable, screen rect (max 60, sorted by path) |
| `click` | `target` | raycasts at the target's centre; `fail` if covered (`occluded_by`), not interactable, or not found |
| `press` | `key` (Input System `Key` names, `+` for a chord: `space`, `leftArrow`, `leftCtrl+s`), `hold_s`? (default 0.1, ≤ 5) | `pass` once the key is down; it is released after `hold_s` and at least one game frame. Check the effect with `wait_until`, not `expect` — the game reads the key on a later frame |
| `call` | `component`, `method`, `args`? (strings), `target`? , `text`?, `match`? | runs a `[AgentQa.Callable]` method. With `target`: on that object's `component` (short or full type name). Without: a static method, `component` = full type name. With `text`: the return value (invariant culture, bools `true`/`false`) is checked like `expect`. A game exception is `fail`; a missing or unmarked method is `error` |
| `expect` | `target`, `text`?, `match`? (`equals`/`contains`), `state`? (`interactable`/`not_interactable`), `absent`? | `pass` / `fail` now; `absent` fails if the parent path is missing (typo guard) |
| `wait_until` | same as `expect`, `timeout_s` ≤ 30 | `pass` / `pending` — the caller polls |
| `checkpoint` | `path`, `name` | screenshot written at the end of the frame |

Every answer carries `"sentinel": "__AGENT_QA_OK__"`. No sentinel means the bridge did
not run — the driver reports exit 3, never a pass. A step with `run` + `id` is cached by
its whole request (last 64), so a resent command after a transport timeout is not executed
twice; `pending` answers are never cached, so a resent `wait_until` looks again.

`AgentQa.ReplayTests` fails when `tests/agent-qa/` holds no macros (zero tests would read as
green), when a macro has an unknown key (JsonUtility would silently drop it) or no
`expect`/`wait_until`, and after 310 s per macro.

## Verified (2026-11-27, Unity 6000.6.8f1, new Input System only, Built-in RP)

Snapshot, click, occlusion and not-interactable failures, `state` and `absent` checks (with the typo guard), idempotent resend (and re-evaluated `wait_until`), `wait_until`,
`checkpoint`, driver `run` (pass → 0, broken expectation → 2 with `fail-01.png`), and
`ReplayTests` (2 macros pass; a broken one fails with the step and reason; an unknown key fails).

Not yet: URP, TextMeshPro text (read by reflection, untested), world-space or 3D
targets.

### `press` — how it reaches the game

- **New Input System only.** The code compiles only with `com.unity.inputsystem` installed
  (`versionDefines` → `AGENT_QA_INPUT_SYSTEM`) and Active Input Handling set to the new
  system or Both. Without it `press` answers `error`. The legacy `Input.GetKey` never sees
  injected keys, even under Both.
- **The keyboard the game already uses** (`Keyboard.current`) gets the key state, so a
  `PlayerInput` already paired with it keeps working. A virtual `AgentQA` keyboard is added
  only when there is none (batchmode).
- **Game view focus.** In the Editor, keys are dropped while another window (Scene view)
  has focus. The driver asks hera to focus the Game view before each `press`; the bridge
  focuses it again and answers `error` if it still is not focused — never a silent drop.
- Gamepad and mouse input are not covered.

## L2 verified (2026-12-01, same spike project: Unity 6000.6.8f1, new Input System, Built-in RP)

- `call`: static and component methods, `text` pass → 0 / mismatch → 2, unmarked method → 3.
- `press`: Game view focused → key arrives. Scene view focused → the bridge refocuses the
  Game view within the same call and the key arrives (synchronous, not a frame late).
  Unknown key name → 3. No key was ever silently dropped.
- `PlayerInput` (Keyboard&Mouse scheme, Send Messages): `press space` fires its Jump action
  on the real keyboard.
- TextMeshProUGUI: `snapshot` and `expect` read its text (reported as type `Text`).
- Replay: driver `run` → 0 with call + press + wait_until + TMP expect; Editor Test Runner
  PlayMode `AgentQa.ReplayTests` 4/4, `press` included.

Not yet: URP, gamepad/mouse, the `error` path when the Game view cannot be focused at all
(e.g. closed), `press` in a batchmode replay.

**Replays reload the scene.** Objects made at runtime outside the scene (e.g. by
`[RuntimeInitializeOnLoadMethod(AfterSceneLoad)]`) are gone after the reload unless the game
recreates them on `sceneLoaded` — a macro that targets one then fails with `not_found`.
