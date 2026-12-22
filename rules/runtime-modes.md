# Runtime Modes — Codex Is a Subagent; Split Is Its Write Boundary

**Global rule. Applies to every project and every domain.**

## Codex is a subagent of this studio (2026-11-15)

> 사장님 원문: *«이 프로젝트 자체는 클로드 코드 스튜디오라서 코덱스는 클로드 코드
> 스튜디오에서 코덱스 CLI를 통해서 여러 가지 일을 하는 방식으로 지금 여러
> 프로젝트에서 진행 중이거든. 그 부분만 빼고 코덱스를 직접적으로 뭔가 하는 건
> 없어.»*

**This is the operating model.** Claude Code runs the studio — orchestration,
gates, artifacts, the sprint loop. Codex does not run a studio of its own; it is
called **from here**, through the Codex CLI, as one more worker. StarDiver has
worked this way since 2026-11-01 (Claude = 총괄·기획·검토, Codex = 개발·디자인 via
`codex exec`).

### How to call it

Field-tested in StarDiver (its archived contract § v7.9-c, 2026-09-23):

| Work | Call |
|---|---|
| Write — art assets (2D/3D, models, rigs, animation) | `python scripts/cli_agent.py codex "<prompt>" --model <m> --effort <e> --cwd <project> --out <file> --write`, as a background Bash job. It closes stdin (left open, Codex waits for input and stalls — 15 minutes lost on 9-23), kills the whole process tree on timeout, and exits 3 when the run produced nothing. The raw form `codex exec -C <project> -m <model> "<prompt>" < /dev/null` still works. |
| Images — concept art, sprites, icons | Same call with `--write`; ask Codex to use its built-in image tool and copy the result into the project. Verified 2026-11-27: a 256×256 sprite in 52 s with no `OPENAI_API_KEY`, so it draws on the ChatGPT plan quota rather than a per-call API bill **[확인 필요: 한도 소진 규칙]**. Feed it the prompts `/asset-spec` writes, then `/remove-bg` → `/asset-audit`. Give it the project as `--cwd`, not a bare output folder: the user's Codex rules create an `Inbox.md` in whatever root it starts in. |
| Read — art references, asset checks (reviews go to Antigravity since 2026-12-12) | The codex plugin's companion: `codex-companion.mjs task --background "<prompt>"`, then `status` / `result`; or `review` / `adversarial-review`. |

- **Do not call it through the `codex:codex-rescue` subagent.** When that
  subagent ends, the Codex turn ends with it (`turn_aborted`, 9-23 incident).
- **Pick the model for the task and pass it explicitly.** Left unset, every task
  runs on the default. If the user keeps a difficulty→model table (their global
  `CLAUDE.md`), follow it; if not, use the default and say so.
- **The prompt is self-contained and carries file links** — Codex sees none of
  this conversation and reads only its own contract file unprompted. Name the
  write pathspec, the done criteria, and where the result goes.
- **Keep Codex's own studio plugin off.** With `codex-code-studios` enabled in
  `~/.codex/config.toml`, every `codex exec` run loads its hooks and skills, and
  its hook reads an absent `runtime.txt` as "Codex runs the full studio". Set
  `[plugins."codex-code-studios@code-studios"] enabled = false` on each machine
  (home computer: done 2026-11-16). That is the user's config — propose it, do
  not write it unasked.
- **If it seems stuck, read its log instead of guessing** —
  `~/.codex/sessions/<date>/rollout-*.jsonl` (`turn_aborted`,
  `rate_limit_reached_type`).

### When to hand it work

> 사장님 결정 (2026-12-12): 계획·기획·코드는 Claude, 2D·3D 그래픽·모델링·리깅·
> 애니메이션 같은 아트 작업은 Codex, 리뷰는 Antigravity. 12-01 의 Codex 중심안을 대체한다.

| Use Codex for | Why |
|---|---|
| Art: 2D/3D graphics, images, sprites, icons, modeling, rigging, animation | Art is its whole job (§ Subscription budget) |
| Art work inside the paths it owns (§ Split mode) | The project's write boundary says who touches the art paths |

Not for: code, planning, design docs, reviews or diagnosis — those stay with
Claude (code) and Antigravity (review). Not for R4 actions, or a step whose
result this turn needs before it can continue.

### What comes back is a subagent's report

Codex output is held to the same rule as any agent's: it describes intent, not
results. **Read the returned diff and run the gates before reporting done.** For art that
replaces something already in the game, that includes a before/after capture of
the same screen for a person to compare: if the new art does not beat the old on
screen, it is not merged (`/asset-audit` Next Steps). While Codex is writing,
nothing else edits its files ([`subagent-collaboration.md`](subagent-collaboration.md) § 2.1).

## Antigravity is a second CLI subagent — the reviewer (2026-11-27, 2026-12-12)

> 사장님 결정 (2026-11-27): Antigravity = 리뷰·읽기 전용, 코드는 쓰지 않는다.
>
> 역할 확정 (2026-12-12, § Subscription budget): 리뷰는 Antigravity 가 맡는다 —
> Claude 가 쓴 코드와 Codex 가 만든 아트 모두. 12-01 의 «Codex 코드 R3 리뷰·3차
> 진단만» 제한을 대체한다.

Antigravity (`agy`, Gemini models) **never writes**. `scripts/cli_agent.py agy`
always runs it in `--mode plan` and refuses `--write`. Because it never writes,
it needs no path ownership in `runtime.txt`.

| Use Antigravity for | Why |
|---|---|
| The R3+ separate review of Claude's code and Codex's art | Author and reviewer from different vendors — the strongest "not the author" for R3+ ([`verify-route.md`](verify-route.md) § 4) |
| A second diagnosis when Claude's first pass is stuck | A different model family does not repeat this context's conclusions |

Its weekly quota now carries every R3+ review, so do not spend it on R1/R2
checks — those stay with the file's own gates and Claude's review.

Call: `python scripts/cli_agent.py agy "<prompt>" --model <m> --cwd <project> --out <file>`.
Its remaining jobs are reviews and diagnosis, so use `gemini-4-hydrogen-high`,
and `-xhigh` only for the hardest. `agy models` lists what the plan exposes.

Two traps, both seen on 2026-11-27:

- **Headless denial looks like success.** Print mode cannot ask for permission,
  so a shell tool call is auto-denied and `agy` still prints `status: SUCCESS`
  with an empty response. The runner turns that into exit 3 and names the denied
  tool. Put «터미널 명령은 쓰지 말고 파일 읽기 도구만 써라» in every prompt. Do not
  reach for `--dangerously-skip-permissions`: a reader has no need for it.
- **`agy` not found while `where agy` finds it** means Python was started through
  the Windows app alias (`WindowsApps\python`), whose sandbox hides
  `%LOCALAPPDATA%\agy`. Run the interpreter's own `python.exe` instead.

Its output is a subagent's report like Codex's: findings to weigh, not a verdict.

## Subscription budget — who carries the load (2026-12-01, roles 2026-12-12)

> 사장님 결정 (2026-12-01): 구독이 Claude Max $100 · ChatGPT Pro $100 · Google AI
> Plus 로 바뀌었다.
>
> 사장님 결정 (2026-12-12): 1. 계획/기획/코드 — 클로드 · 2. 2D·3D 그래픽, 모델링,
> 리깅, 애니메이션 등 아트 작업 — 코덱스 · 3. 리뷰 — 안티그래비티. 12-01 의 «Codex
> 가 구현·리뷰·대량 읽기까지 맡는» 배분을 대체한다.

What each plan allows, as published on 2026-12-01. None of the three gives a
number, so plan by shape, not by count:

| Runtime | Plan | Limit shape | Source |
|---|---|---|---|
| Claude Code | Max 5x ($100) | 5-hour window **and** a weekly cap | Anthropic Max help page, via [whizi.io](https://whizi.io/resources/claude-max-limits/) (2026-11-14) |
| Codex | ChatGPT Pro ($100) | **No 5-hour window** since 2026-10-07; weekly cap only | OpenAI pricing page, via [morphllm.com](https://www.morphllm.com/codex-pricing) (2026-11-05) |
| Antigravity | Google AI Plus | **Weekly quota only** — no 5-hour refresh, no paid overage; Gemini CLI lists Plus as unsupported | [antigravity.google/docs/plans](https://antigravity.google/docs/plans/) |

So the split is:

| Who | Takes | Does not take |
|---|---|---|
| **Claude** | Orchestration, planning, design docs, **code** (implementation and tests), gates, artifacts, final judgement on every report | Art assets — those go to Codex |
| **Codex** | **Art**: 2D/3D graphics, image generation, modeling, rigging, animation | Code, reviews, diagnosis |
| **Antigravity** | **Review**: the R3+ separate review of Claude's code and Codex's art, second diagnosis — read-only | Writing anything |

What this costs: code now spends Claude's 5-hour window and weekly cap, and every
R3+ review spends Antigravity's single weekly quota, so the fallback below will
fire more often than under the 12-01 split.

**When Antigravity's quota runs out**, the runner exits 3 (empty result). That is
no verdict, not a pass ([`verify-route.md`](verify-route.md) § 3). The R3 review
then goes to a separate Claude subagent under the same § 4 brief, and the report
names the substitution: `reviewer: claude subagent (agy exit 3)`. Do not retry
`agy` the same week, and do not hand the review to Codex.

**When a weekly cap runs out under scheduled work** (any runtime). Scheduled
tasks keep firing while the cap is empty and fail one by one; nothing re-runs
them when the cap comes back. AutoGameMarketing (2026-12-14~16) lost four
collection runs this way and recovered them by hand. So, in a project that runs
scheduled work on a capped runtime:

1. **Write down the cap state when it gets low** (remaining %, reset time, any
   reset credit used) in the project's status file — one line, not a log.
2. **Pause what can wait** (content production, bulk reads) before the cap hits
   zero, instead of letting it fail. Keep the checks that only read and report.
3. **Every run that failed while the cap was empty goes on a list** with its
   time window. After the reset, re-run that list *for the windows it missed*
   (a daily collection re-runs for the missed day, not today), then close it.
4. A run that failed for the cap is **could not run (exit 3)**, never "nothing
   to report". A report that says "no change" for a run that never ran is the
   failure this rule exists for.
5. Do not move the work to another runtime to dodge the cap unless the split
   above already gives that runtime the work — the Antigravity fallback is the
   one sanctioned substitution.

Re-check these limits when a plan changes or a runtime starts hitting its cap
early; the sources above are the place to start.

## The three modes

| Mode | What it means now | This plugin's job |
|---|---|---|
| `claude` | Claude Code runs the studio; Codex (art) and Antigravity (review), if used, take tasks case by case | **Full studio.** Orchestrate the agents, run every gate, own every artifact. This is the default. |
| `split` | Claude Code runs the studio, and **Codex owns a declared set of paths** (since 2026-12-12, art asset paths) | **Full studio, but never write a path Codex owns** — hand that work to Codex (§ How to call it) and review what comes back. § Split mode. |
| `codex` | Codex runs a studio of its own (`codex-code-studios`) | **Deprecated** (next release after v0.6.7) — no project is worked this way any more. The hook still parses it and flags it; it stays for at least one minor version. **Stand down**: answer questions and do explicitly requested one-off edits only. Confirm with the user and change the file. |

## How a session knows which mode it is in

**At session start, `hooks/detect-runtime-mode.sh` prints
`RUNTIME_MODE=<claude|codex|split|invalid>`** — read that line rather than
globbing for the file yourself, the same way `PROJECT_TYPE` is read rather than
re-derived.

Its source is **`production/runtime.txt`**: line 1 is the mode, exactly one of
`claude`, `codex`, `split` (case and surrounding whitespace are forgiven; a CRLF
or a BOM does not break it). Absent or empty means `claude`.

**`invalid` is not a default — it is a stop.** Unrecognised content never falls
back to `claude`, because the two error directions are not symmetric: reading
`codex` as `claude` makes this runtime act on a project another runtime owns,
and that overwrite is invisible to both sides. Reading it the other way only
makes this runtime idle. On `invalid`, ask the user and fix the file before
touching anything.

**Do not infer the mode from ambient signals.** An `AGENTS.md` or a `.codex/`
directory in the project proves only that Codex was configured here at some
point — not that it is working this task, and not which lines it owns. This is
the same failure `production/track.txt` exists to prevent: *every detection
signal is a build artifact of a stack already chosen*, so the signal is missing
exactly when the question first matters. Ask the user and write the answer down.

`runtime.txt` and `track.txt` are independent axes. `track.txt` says *what is
being built* (game / product); `runtime.txt` says *who is building it*. Neither
one implies the other.

## Split mode — partition write ownership before starting

[`subagent-collaboration.md`](subagent-collaboration.md) § 2.1 already states the
rule for parallel subagents: *write ownership is partitioned before spawning —
two agents never get the same file, because a lost Edit is the one failure mode
that reports success.*

**Split mode is that same failure, one level up, and worse.** Two subagents at
least share an orchestrator that knows what it dispatched. Claude Code and Codex
share nothing — not a session, not a context window, not a tool log. Neither one
can see that the other just rewrote the file it is holding in memory, and the
loser of the race reports success either way.

So in `split` mode, before any work begins:

1. **Write the partition down** in `production/runtime.txt` under the mode line —
   which paths each runtime owns. Paths, not topics; a topic is not something a
   file-write can be checked against.
2. **Touch nothing outside your partition.** Not "ask first" — do not write it.
   If work needs a path Codex owns, hand it to Codex with that pathspec
   (§ How to call it); a path neither side owns, report and stop.
3. **Re-read before you edit**, every time. The file may have moved since this
   session started, and no hook will tell you.

Unpartitioned paths are unowned, and unowned means nobody writes them until the
user assigns them.

**The partition says who writes, not who checks.** If one runtime's R3+ work is
to be reviewed by the other ([`verify-route.md`](verify-route.md) § 4 — the
reviewer is not the author), add a `review:` line to the partition, e.g.
`review: claude reviews codex`. The hook echoes it with the rest of the
partition. Without that line, review stays inside the authoring runtime — a
separate subagent plus the script gates — and R4 goes to the user, exactly as in
single-runtime mode.

### Memory is a repository file, not a runtime feature

Claude Code's auto memory (`~/.claude/projects/*/memory/`) lives outside the
repository, so **Codex cannot read it**. In a split project anything recorded
there is a rule only one of the two workers obeys. StarDiver found 171 owner
instructions and decisions sitting in it, and its `CLAUDE.md` cited memory
entries by name in seven places — evidence the Codex side had no way to open
(inbox 2026-10-01). Codex's own memories feature has the same problem in the
other direction.

So in `split` mode, write everything worth keeping into the repository, by kind:

| Kind | Home |
|---|---|
| Standing rule for both runtimes | `CLAUDE.md` — the one body. `AGENTS.md` points to it and summarises the core ([§ One body](#one-body-claudemd-agentsmd-points-to-it)) |
| Settled call | the pinned-decision section ([`decision-lifecycle.md`](decision-lifecycle.md)) or an ADR |
| Request from one runtime to the other | the project's inbox file |
| Where work stands | `production/session-state/active.md` ([`work-records.md`](work-records.md)) |
| Any other fact | a shared index document the contract pair links to |

Then turn the per-runtime memory off so nothing new lands there:
`"autoMemoryEnabled": false` in the project's `.claude/settings.json`, and
`memories = false` under `[features]` in the Codex config. That is the user's
settings file — propose it, do not write it unasked.

### One body: `CLAUDE.md`, `AGENTS.md` points to it

Two files kept "the same" drift. ZZZ-Project's pair still carried the November
role split and an old account months later (ZZZ #314, 2026-12-21); every rule
had to be written twice and one copy was always behind. So the rules live in
`CLAUDE.md` only, and `AGENTS.md` says where they are plus a short summary of
what Codex cannot miss (its role, the paths it owns, what it must never touch).

Neither CLI joins the two files for you:

- **Codex does not follow links in `AGENTS.md`.** It loads one instruction file
  per directory (`AGENTS.override.md` → `AGENTS.md` → `project_doc_fallback_filenames`)
  and has no import syntax; a link is read only if the model chooses to open it
  ([Codex docs](https://learn.chatgpt.com/docs/agent-configuration/agents-md),
  [openai/codex#8759](https://github.com/openai/codex/issues/8759)). So
  `scripts/cli_agent.py codex` puts "read `CLAUDE.md` first" at the head of the
  prompt whenever `CLAUDE.md` exists in `--cwd`. A Codex started by hand outside
  this runner sees only the summary — keep the summary sufficient for art work.
- **Claude Code reads `AGENTS.md` only when there is no `CLAUDE.md`** (2.1.277,
  default "Project instructions" setting). With both present it reads `CLAUDE.md`
  alone, so nothing Claude needs may live only in `AGENTS.md`.

**Moving a project that kept two copies:** diff the files; carry into `CLAUDE.md`
whatever `AGENTS.md` has that `CLAUDE.md` lacks — but a line that disagrees is
stale on one side, so show it to the user instead of choosing; then rewrite
`AGENTS.md` as pointer + summary. Old text stays in git history. That is a
change to the project's own contract: propose it, do not do it unasked.

**When handing work to the other runtime, put file links in the instruction.**
The only thing either side reads without being told is its own contract file;
"see the decision from last week" points at nothing.

### Which strengths go to which runtime

Per project, written as paths in `runtime.txt`. Since 2026-12-12 the default is:
Codex owns the art asset paths only (e.g. `Assets/Art/**`, `Assets/Animations/**`),
and code, settings, packages and docs stay with Claude. Write the paths the project
actually uses.

StarDiver's partition (2026-11-01: Codex owns `Assets/**`, `ProjectSettings/**`,
`Packages/**` and most of `Tools/**`) predates this and gives Codex code. Re-cut
it with the user before the next split-mode task there.

## Cross-repo relationship

**Settled studio policy lives here, in `claude-code-studios`** (2026-11-15). The
earlier instruction in `codex-code-studios/AGENTS.md` (2026-09-07: 확정된 공통
운영 원칙은 그 저장소에 반영한다) was written when Codex ran its own studio; that
file now carries a dated note pointing back here (codex-code-studios 19c3e70).

- A policy change is finished when it lands here. Do not report it as
  "pending in the sibling" — the sibling no longer runs any project.
- Do not port new policy into `codex-code-studios`, and do not create a second
  canonical copy of anything. Link, do not fork.

Note that `codex-code-studios/CLAUDE.md` is currently a verbatim copy of this
repo's older guide and advertises 45 agents that do not exist in that tree. Its
`AGENTS.md` marks it a transition-compatibility shim, not a source of truth.
**Do not trust it, and do not port anything from it back into this repo.**
