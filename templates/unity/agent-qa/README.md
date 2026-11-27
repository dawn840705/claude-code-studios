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

In a `split` runtime project these paths belong to Codex (`rules/runtime-modes.md`).

## Steps

| `do` | Fields | Answer |
|---|---|---|
| `snapshot` | — | active UI: path, type, text, interactable, screen rect (max 60, sorted by path) |
| `click` | `target` | raycasts at the target's centre; `fail` if covered (`occluded_by`), not interactable, or not found |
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
targets, keyboard/gamepad input (`press`) and game functions (`call`) — planned for L2.
