# inbox — 다른 프로젝트에서 올라온 노하우

이 플러그인을 **쓰는** 프로젝트에서 겪은 일을, 이 플러그인을 **고치는** 세션으로
넘기는 한 방향 수신함. 적는 곳은 여기 하나, 판정하는 곳도 여기 하나다.

## 적는 법

파일 끝에 항목을 덧붙인다. 네 줄이면 된다 — 양식을 지키는 것보다 **적어두는 것**이 중요하다.

```markdown
## 2026-09-19 · 출처: <프로젝트 이름 또는 경로>
- **무슨 일**: 실제로 벌어진 일. 관찰된 사실만 — 원인 추정은 다음 줄에.
- **제안**: 플러그인이 어떻게 달라져야 하는가. 모르겠으면 "모름"이라고 적는다.
- **상태**: 대기
```

- **`무슨 일`에는 재현 가능한 것을 적는다** — 어떤 스킬/에이전트/훅이었는지, 무엇을 기대했고 무엇이 나왔는지.
  여기 적히는 세션은 이 저장소를 못 본 세션이므로, "그때 그거"는 나중에 아무도 못 찾는다.
- **한 항목 = 한 가지 일.** 세 가지를 겪었으면 항목 세 개다.

## 처리하는 법 (이 저장소 세션)

1. `상태: 대기` 항목을 읽는다.
2. 같은 얘기가 이미 `rules/` · `docs/` · `CLAUDE.md` 에 있는지 먼저 본다 — 대개 있다. 있으면 **반려**.
3. 고칠 값이 있으면 고치고, 상태를 갱신한다:
   - `반영됨 (<커밋 해시>)` — 커밋이 없는 반영은 반영이 아니다.
   - `반려 (<한 줄 이유>)` — 왜 안 고쳤는지 남겨야 같은 항목이 두 번 안 올라온다.
   - `보류 (<막힌 것>)` — 결정·데이터·권한이 없어서 못 한 것. 실패가 아니다.
4. **처리된 항목은 지우지 않는다.** 반려 이유가 곧 이 플러그인의 설계 기록이다.

항목 하나가 규칙 한 줄로 끝나면 여기서 바로 고친다. 여러 스킬·문서를 건드려야 하면
`/lesson-log` 로 레슨을 먼저 남기고 쪼갠다.

---

<!-- 여기부터 항목. 오래된 것이 위, 새 것이 아래. -->

## 2026-09-19 · 출처: StarDiver (`C:\StarDiver` · Unity 6 게임 · game 팩)
- **무슨 일**: 기본 설치 상태에서 **스킬 26개가 이름만 남고 설명이 잘린다.** 잘린 스킬은 자동 발동이 안 되고 슬래시로만 돈다. 호스트가 스킬 이름+설명 목록에 주는 예산이 컨텍스트의 **1%** 인데 v0.6.4 시점 플러그인 설명 합계가 24,923자였다 (프로젝트 스킬 2,361자 별도). 알파벳순 `smoke-check` 이후가 통째로 날아가 `team-*` 10종 전부 · `start` · `sprint-*` · `story-*` · `sot-audit` · `spatial-audit` 가 포함됐다. **팀 오케스트레이터 10종이 한 달 넘게 자동 발동 불가였고 아무 경고도 없었다** — 잘렸다는 표시가 어디에도 안 뜬다. 프로젝트 `.claude/settings.json` 에 `"skillListingBudgetFraction": 0.05` 를 넣어 해소했고 v0.6.6(스킬 90)에서도 5% 안에 들어간다.
- **제안**: 설치 시점에 이 함정을 알려야 한다. ① `session-start.sh` 가 설명 합계를 재서 **기본 1% 예산을 넘으면 한 줄 경고** (`verify_install.py` 가 레지스트리를 읽는 것과 같은 성격 — 「있는데 안 올라온다」를 잡는 게이트) ② 또는 README 설치 절에 `skillListingBudgetFraction` 를 필수 설정으로 명기. 스킬이 90개인 플러그인은 기본 예산으로는 온전히 안 올라온다는 것이 구조적 사실이다.
- **상태**: 반영됨 (12b0f57) — `session-start.sh` 가 설정 부재 시 설명 총량과 함께 경고 + README 설치 절에 필수 설정. 단 `skillListingBudgetFraction` 키와 1% 기본값은 2026-10-05 기준 호스트 공식 문서에 없다 — 근거는 이 항목의 실측뿐이라 README 에도 그렇게 적었다

## 2026-09-19 · 출처: StarDiver (`C:\StarDiver`)
- **무슨 일**: `rules/` 의 전역 규칙 중 **다섯이 세션에 안 실린다.** 이 세션 SessionStart 실측 — 실린 것 = `self-loop`("=== Self-Loop Rule (always active) ===") · `route-hint`("=== Route Hint ===") · `runtime-modes`(v0.6.5 리더). **안 실린 것 = `verify-route` · `decision-lifecycle` · `claim-confidence` · `subagent-collaboration` · `work-records`.** `lesson-capture` 는 규칙이 아니라 건수 한 줄("Lesson Ledger: 88 lessons recorded")로만 실렸다. 규칙 파일은 저장소에 있으나 모델이 그 존재를 모르므로, «always active» 로 쓰인 규칙과 안 실린 규칙이 겉으로 구분되지 않는다.
- **제안**: `session-start.sh` 가 그 다섯도 **각 3~5줄 요약**으로 stdout 에 찍는다 (원문 전량이 아니라 «언제 무엇을» 만 — 매 세션 토큰이 든다). 요약을 규칙 파일 frontmatter 나 첫 절에서 뽑으면 본문과 어긋나지 않는다. 반대로 실을 계획이 없는 규칙은 파일 머리에 «주입 안 됨 — 참조 문서» 로 적어 구분한다.
- **상태**: 반영됨 (12b0f57) — 다섯 규칙을 «언제 무엇을» 한 줄씩 `session-start.sh` 에 실었다. 요약은 self-loop·route-hint 와 같은 방식(훅 안에 직접)이고 frontmatter 추출은 안 했다 — 규칙 다섯 줄에 파서를 붙이는 건 과하다. `work-records.md` §3 에 «새 전역 규칙은 요약 한 줄도 추가해야 실린다» 를 적어 다음 누락을 막는다

## 2026-09-19 · 출처: StarDiver (`C:\StarDiver`)
- **무슨 일**: **PostToolUse 훅 6종의 출력이 자율 실행 중인 모델에 안 닿는다.** exit 0 + 평문 stdout 이라 사용자 터미널에만 보인다. 사람이 보고 있는 세션에서는 작동하는 것처럼 보이지만, 사람이 안 보는 사이 돌 때는 훅이 지적을 해도 모델이 모른 채 다음 편집으로 넘어간다 — `unity-meta-check.sh` · `unity-animator-string-lint.sh` · `validate-assets.sh` 처럼 «고칠 것을 알려주는» 훅이 특히 그렇다.
- **제안**: 6종을 같은 헬퍼(`hooks/lib/`)를 거치게 하고 `{"hookSpecificOutput": {"additionalContext": "<한 줄>"}}` JSON 으로 내보낸다. 한 줄 요약만 — 전문을 실으면 매 편집마다 토큰이 든다.
- **상태**: 반영됨 (12b0f57) — `hooks/lib/emit-context.sh` 로 `additionalContext` 한 줄. Claude 쪽 PostToolUse 훅은 6종이 아니라 4종(`validate-assets` 이름 경고 · `validate-skill-change` · `unity-meta-check` · `unity-animator-string-lint`)이고 넷 다 옮겼다. exit 2 경로(잘못된 JSON)는 원래 닿으므로 그대로

## 2026-10-01 · 출처: StarDiver (Unity 6 게임 · Claude+Codex 두 손 운영)
- **무슨 일**: 자동 메모리(`~/.claude/projects/*/memory/`)에 사장님 지침·결정 171개가 쌓여 있었는데, 같은 저장소를 쓰는 Codex 는 그걸 **볼 수 없었다**. 프로젝트 CLAUDE.md 도 메모리 이름을 근거로 7곳 인용하고 있어 Codex 에게는 없는 근거였다. 사장님 지시로 메모리를 폐지했다 — `autoMemoryEnabled:false` · `autoDreamEnabled:false` · Codex `[features] memories=false`, 171개는 내용별로 계약서(CLAUDE.md↔AGENTS.md 짝)·결정 아카이브·Inbox·상태 문서·`Documents/Shared-Knowledge/` 색인으로 이관.
- **제안**: 여러 에이전트가 한 저장소를 쓰는 프로젝트를 위한 규칙 — «기억 = 저장소 파일». 내용 종류별 자리 표(상시 규칙 → 계약서 짝 · 판정 → 결정 기록 · 요청 → 수신함 · 상태 → 상태 문서 · 그 밖 사실 → 공유 색인)를 템플릿으로 제공하고, `/start` 나 설치 점검이 두 에이전트 운영을 감지하면 자동 메모리 끄기를 안내한다. 상대 에이전트에게 일을 넘길 때 관련 파일 **링크**를 지시문에 넣는 것도 같이 (자동으로 읽히는 건 계약서뿐).
- **상태**: 반영됨 (12b0f57) — `rules/runtime-modes.md` § Memory(종류별 자리 표 · 자동 메모리 끄기 제안 · 넘길 때 파일 링크) + split 모드에서 `detect-runtime-mode.sh` 가 한 줄 상기. `/start` 감지와 별도 템플릿 파일은 안 만들었다 — split 은 `runtime.txt` 로 이미 판정되고 그 훅이 매 세션 찍는다

## 2026-10-01 · 출처: StarDiver
- **무슨 일**: 사장님이 *«내 생각은 의견이고 너는 그 의견을 기반으로 더 좋은 생각이 있는지, 잘못된 생각인지, 보완해서 제3의 결정을 할 근거를 찾아 진행해. 내가 결정을 다 해주면 너무 비효율적이야»* 라고 기조를 바꿨다. 그 전까지 에이전트는 사장님 발화를 명령으로 받아 그대로 실행하거나, 근거가 이미 문서에 있는 판정까지 되물었다 (같은 날 실례: 설정 문서가 답을 갖고 있던 사망 화면 표기를 사장님께 물음).
- **제안**: 오케스트레이터·디렉터 계열 에이전트와 계약서 템플릿에 «사용자 발화 = 입력 · 채택/보완/반대/제3안을 근거로 정하고 이유를 결정 기록에 남긴다 · 사용자 게이트는 돈·최종 시각 채택·체감 판정 등 계약에 적힌 것만» 절을 둔다. 하위 실행 에이전트 쪽은 «지시 = 의도 + 출발점 · 더 나은 수단이면 그 길로 가고 회신에 역제안».
- **상태**: 반영됨 (e6b9c4b) — 사용자 결정(2026-10-05): 기본값은 두고 프로젝트 옵트인. `rules/decision-lifecycle.md` § 4.1 에 `## 결정 권한` 절 양식, 에이전트 41종 Collaboration Protocol 에 그 절을 따르라는 한 줄. 확정 항목·R4 는 위임 밖. StarDiver 는 자기 CLAUDE.md 에 이 절을 넣으면 된다

## 2026-10-01 · 출처: StarDiver
- **무슨 일**: 로비 카메라가 걸을 때 미세하게 위아래로 출렁였다. 원인은 카메라 추적 높이를 **매 프레임 캐릭터 렌더러 bounds 중심**으로 다시 계산한 코드 (애니메이션·천 시뮬레이션으로 bounds 가 매 프레임 변함 + 매 프레임 `GetComponentsInChildren`). 이어 전수 감사(476 파일 · 16.5만 줄)에서 같은 류가 총구 위치에 한 곳 더, 대상이 없는 씬에서 매 프레임 `GameObject.Find` 를 헛도는 UI 5개, 물리 쿼리 할당 3곳, 참조 0 파일 42개(9,358줄 · 일회성 Editor 빌더 다수), 7,532줄 단일 컨트롤러가 나왔다. 같은 날 조작 버그도 «두 시스템이 같은 값(조준 yaw)을 덮어쓰는 되먹임» 이었다.
- **제안**: 코드 리뷰 스킬·Unity 훅의 점검 축에 넣는다 — ① Update/LateUpdate/FixedUpdate 안의 `GetComponent*`·`Find*`·LINQ·`RaycastAll`/`OverlapSphere` ② 애니메이션·물리 값(bounds 등)을 카메라·판정 기준점으로 매 프레임 재계산 ③ 같은 상태를 두 컴포넌트가 쓰는 곳 ④ 일회성 Editor 도구·실험 코드는 그 작업이 끝날 때 삭제 (git 이력이 보관소). 죽은 코드 판정 시 «참조 0 ≠ 죽음» 경고 (자기 부팅 `RuntimeInitializeOnLoadMethod`·리플렉션·메뉴 전용).
- **상태**: 반영됨 (12b0f57) — `/code-review` Phase 6 에 ①②③ (프레임마다 찾기·할당 · 움직이는 값에서 기준점 재계산 · 한 상태 두 작성자), `/tech-debt` 스캔에 ④ 삭제 후보 + «참조 0 ≠ 죽음» 확인 목록. Unity 훅으로는 안 넣었다 — Update 본문 안인지 bash 정규식으로 판정하면 오탐이 더 많다

## 2026-10-01 · 출처: StarDiver
- **무슨 일**: 실기 피드백을 «녹화 + 말하면서 플레이 + 걸리는 순간 키 한 번(마커)» 으로 받고, 영상 음성을 로컬 faster-whisper 로 전사해 발언 시각마다 프레임·게임 상태 로그를 붙이는 분석 도구를 만들었다. 15분 실기에서 **기본 VAD 필터(small)가 게임 소리에 묻힌 목소리를 놓쳐 뒤 10분 발언을 통째로 잃었다** — `vad_filter=False` + medium 으로 다시 돌려 87줄을 회수했다. 영상 시작 UTC 는 ffprobe `creation_time` 으로 게임 로그와 맞았다.
- **제안**: 플레이테스트 관련 스킬(체크리스트·실기 분석)에 «음성 피드백 + 마커 + 상태 JSONL → 전사·프레임 묶음» 절차를 선택지로 추가. 게임 소리가 깔린 녹화는 VAD 끄기·medium 이상을 기본값으로. 마커 키가 실제 빌드에서 동작하는지(파일이 생기는지) 를 빌드 전달 게이트에 넣을 것 — 이번에 마커가 안 찍힌 빌드가 전달됐다.
- **상태**: 반영됨 (12b0f57) — `/playtest-report` Analyze 모드에 선택 입력으로 녹화+발화+마커+상태 JSONL 절차, VAD 끄기·medium 이상 기본, ffprobe 시각 맞춤, 빌드 전달 전 마커 파일 생성 확인

## 2026-10-01 · 출처: StarDiver (game 팩)
- **무슨 일**: 사장님이 *«몬스터가 나를 조준하는 건 이상하지 않아? 로봇 팩션도 아니고»* · *«발사체는 몬스터의 발사 부위에서 생성돼야 해»* 라고 짚었다. 실측 — 벌레 몬스터가 레이저형 조준선·히트스캔·화염 폭발을 쓰고, 원거리 발사체 전부가 «몸 중심 + 고정 오프셋» 에서 생성(발사 소켓 0). 설정 감사 3갈래(몬스터·시스템·공간)에서 P0 14건.
- **제안**: game 팩의 몬스터·VFX·레벨 리뷰 스킬에 «설정 정합» 축 — 공격 예고·연출이 그 팩션 문법(생체/기계/마법)과 맞나 · 공정성은 예고를 없애지 말고 수단을 바꿔 지킨다 · **발사체·이펙트는 실제 부위 소켓에서 생성** (Rig 계약에 소켓 필수). 품질 게이트 템플릿에 «설정상 말이 되나 · 어디서 나오나» 문항.
- **상태**: 반영됨 (12b0f57) — `/team-combat` Phase 1(팩션별 공격 문법 · 발사 부위 명시) · Phase 3(리그 소켓에서 생성, 오프셋 금지) · Phase 5(설정 정합 확인), `/asset-spec` 캐릭터 스펙에 발사 소켓 목록

## 2026-10-05 · 출처: StarDiver

- **무슨 일**: Codex 쪽 짝 플러그인(codex-code-studios 0.7.4)의 PostToolUse 훅이 Windows 에서 고아 프로세스를 남겨 20분 만에 bash 280·python 110 개가 쌓였다(CPU 고갈, 사장님이 작업관리자에서 발견). 원인 = `hooks/run-bash.py` 가 `subprocess.run` 으로 bash 를 띄우고, 호스트가 timeout 으로 python 래퍼만 죽이면 bash 손자가 남는다 + `validate-assets.sh` 의 `INPUT=$(cat)` 가 stdin 을 무기한 기다린다 + Unity 프로젝트에 소문자 에셋 규칙이 맞지 않는다. Claude 쪽 플러그인 훅(`run-bash` 계열)도 같은 래퍼 구조면 같은 위험이 있다 — 이 세션에서도 `validate-commit.sh` bash 가 남아 있는 것을 봤다.
- **제안**: 공통 훅 래퍼를 «타임아웃 + 프로세스 트리 종료 + stdin 명시 전달/닫기 + 대상 파일 없으면 bash 미기동» 으로 통일하고, 두 플러그인(Claude·Codex) 이 같은 래퍼를 쓰게 한다. Unity 레이아웃 감지 시 소문자 에셋 규칙 끄기. 훅마다 동시 실행 상한. 짝 기록 = `C:\codex-code-studios\inbox.md` 같은 날짜 항목.
- **상태**: 반영됨 (12b0f57, Claude 쪽 해당분만) — 이 플러그인은 `plugin.json` 에서 `bash` 를 직접 띄워 `run-bash.py` 같은 Python 래퍼가 없다. 한 일: 모든 Bash 호출마다 도는 `validate-commit.sh` 와 `validate-assets.sh` 가 대상이 아니면 레이아웃 감지 전에 나간다. 소문자 에셋 규칙은 v0.6.2 부터 Unity 에서 PascalCase 로 바뀌어 있다. 안 한 것: 프로세스 트리 종료·동시 실행 상한 — 호스트가 타임아웃 때 자식까지 죽이는지는 공식 문서에 없고, bash 훅 안에서 `kill 0` 류로 처리하면 Windows 에서 호스트까지 맞을 수 있다. 래퍼 통일은 `codex-code-studios` 쪽 작업

## 2026-10-07 · 출처: StarDiver (8-26 발주 «플러그인 2모드 M1» § 2-a 이관 · StarDiver OW-125)
- **무슨 일**: 8-26 StarDiver 결정(PL-3 = go)으로 «에이전트가 Codex 단독으로 바뀌어도 남는 것(규칙·템플릿·스크립트·프롬프트·판정 게이트)을 본체로 가른다» 는 발주가 나갔는데, 집행처가 이 저장소라 StarDiver 쪽에서 6주간 🟢 착수 가능으로만 남았다. 10-07 실측: 이 저장소에 `core/`·`adapters/` 디렉터리가 없다 — 분리는 아직 0. 원 범위 = `rules/` · `templates/` · `scripts/*.py` 를 `core/{rules,templates,scripts}/` 로, 스킬·에이전트 **프롬프트 본문**을 `core/prompts/<name>.md` 로, Claude 쪽 `skills/*/SKILL.md`·`hooks`·`agents` 는 `adapters/claude/` 에 배선만 남긴다. 조건 = 플러그인 **동작 변경 0** (분리 전후 스킬 발동 목록 동일 · 훅 같은 이벤트에 같은 스크립트 · 상태선 출력 동일). 원 발주 = StarDiver `Documents/Orders/Order-20260826-Plugin-Two-Mode-M1.md` § 2-a.
- **제안**: 짝 플러그인 `codex-code-studios` 가 이미 따로 있으므로 «본체를 한 저장소에서 공유» 가 아직 필요한지부터 판정한다 — 두 플러그인이 규칙·템플릿을 각자 복제해 어긋나고 있으면 분리 가치가 있고, 어긋남이 없으면 반려가 맞다. 진행하면 경로 참조(`paths:` 프런트매터 · 훅 상대 경로)만 바꾸고 `verify_install.py` + eval 스위트 diff 0 으로 회귀를 본다.
- **상태**: 반려 (전제가 바뀜) — 사장님 2026-11-15: Codex 는 이 스튜디오가 Codex CLI 로 부르는 하위 에이전트이고, 자기 스튜디오를 따로 돌리지 않는다. Codex 가 플러그인 본체를 읽을 일이 없으니 `core/`·`adapters/` 로 가를 이유가 없다. 대신 `rules/runtime-modes.md` 에 하위 에이전트로 맡기는 법을 적고 `codex` 모드를 deprecated 로 돌렸다 (7bc90dd). 처음엔 `split` 도 deprecated 로 했다가 되돌렸다 — StarDiver 가 11-01부터 `split` 을 «Claude 총괄 · Codex 가 제품 코드» 쓰기 경계로 쓰고 있다. 그래서 § 2-b 의 `review:` 줄(8915087)도 살아 있다. 부르는 법도 StarDiver 실측(`codex exec … < /dev/null`, rescue 서브에이전트 금지)으로 고쳤다 — (ff3c51f)

## 2026-10-07 · 출처: StarDiver (8-26 발주 «플러그인 2모드 M1» § 2-b 이관 · StarDiver OW-125)
- **무슨 일**: 같은 발주 § 2-b 는 «모드 스위치 한 파일» `production/lanes.yaml` (`mode: dual|solo` · implementer · planner · reviewer · gates · boards) 을 두고, 훅·계약서·조감도가 그 파일을 읽어 `solo` 일 때 리뷰 대기 대신 «스크립트 게이트 + 사용자» 로 라우팅하는지 드라이런으로 보이라는 것이었다. 10-07 실측: 이 저장소에는 이미 `rules/runtime-modes.md` + `production/runtime.txt` (`claude|codex|split` · split 이면 분담 pathspec) 와 `detect-runtime-mode.sh` 가 있다 — 축은 다르지만(«누가 짓나» vs «리뷰를 누가 하나») 같은 문제를 푼다. StarDiver 도 지금 `runtime.txt` 의 `split` 으로 운영한다.
- **제안**: `lanes.yaml` 을 새로 만들지 말고 `runtime.txt` 로 충분한지 대조한다. 빠진 것이 «리뷰·수용 게이트를 누가 쥐나(구현 손과 다른 손)» 뿐이면 `runtime.txt` split 분담 절에 그 한 줄을 더하고 이 항목은 반려(중복). 원 발주 = `Order-20260826-Plugin-Two-Mode-M1.md` § 2-b. (§ 2-c 보드 3종 저장소 이전은 StarDiver 쪽 일이고 8-28 보드 Codex 이관 때 state JSON 이 저장소에 커밋돼 이미 소멸 — 여기 몫 아님)
- **상태**: 반려 (`lanes.yaml` 은 중복 — `runtime.txt` 로 충분) · 빠진 한 칸만 반영됨 (8915087). 대조 결과: `mode` 는 `claude|codex|split` 이 다루고(solo = claude 또는 codex, dual = split), implementer·planner 는 split 경로 분담이 다루고, gates 는 런타임과 무관한 스크립트다. 빈 칸은 reviewer 뿐이라 `rules/runtime-modes.md` 분담 절에 `review:` 줄을 더했다. 그 줄이 없으면 같은 런타임 안의 별도 서브에이전트(`verify-route.md` § 4)와 게이트가 검토하고 R4 는 사용자 몫이다. 발주가 바란 «solo 이면 리뷰 대기 대신 게이트 + 사용자» 는 이 기본값과 같다. 남은 일: 공통 정책이라 `codex-code-studios/rules/runtime-modes.md` 에도 같은 줄이 들어가야 한다 — 그쪽은 미반영

## 2026-11-15 · 출처: 맥북 세션 «[맥북] 프로젝트 상태 점검» → 홈컴퓨터 요청
- **무슨 일**: 이 플러그인이 실제로 쓸모가 있는지 맥북 세션 기록(`~/.claude/projects/*/*.jsonl`, 08-27~11-15)으로 집계했다. 스킬 90개 중 모델이 부른 것은 `/lesson-review` 1회, 직접 입력한 스튜디오 슬래시 명령은 0회. 에이전트는 약 175회 호출됐는데 45개 중 22개만 쓰였고, 월별로 9월 148 → 10월 15 → 11월 9회로 줄었다(9월분 대부분이 SRPGS 한 세션 95회). 한 번도 안 쓰인 에이전트 23개에는 프로그래머 계열 전부와 humanize 4종이 들어 있다. humanize 는 `~/.claude/skills`·`~/.claude/agents` 에 원본(`vendor/im-not-ai`) 사본이 따로 있고, 실제로 불린 것은 그 사본뿐이다(에이전트 50·스킬 20회). 플러그인은 사용자 범위로 켜져 있어 APM(24세션)·Develrocket(29세션)·SoloForge(14세션)처럼 한 번도 안 쓰는 프로젝트에도 세션마다 시작 안내 약 5천 자와 스킬 설명 약 2.5만 자가 실린다. `skillListingBudgetFraction` 이 설정돼 있지 않아 스킬 목록 뒤쪽은 설명이 잘린다.
- **요청 (홈컴퓨터)**: 아래 스크립트를 홈컴퓨터에서 그대로 돌리고, 출력 전체를 이 항목 아래 `- **홈컴퓨터 결과**:` 로 붙여 푸시해 달라. 저장소 안에 파일로 만들지 말고 임시 위치에서 `python -I audit.py` 로 돌린다. 읽기만 하는 스크립트다. 결과를 보고 맥북 쪽에서 (1) 설치 범위를 사용자 → 쓰는 프로젝트로 좁힐지 (2) 안 쓰는 스킬·에이전트를 deprecated 로 표시할지 (3) humanize 를 한 벌로 합칠지 정한다. 지우는 건 홈 데이터를 본 뒤에, 한 마이너 버전 동안 deprecated 로 둔 다음이다.
- **상태**: 반영됨 (6425327) — 두 기기 합계 스킬 17회(90개 중 4개: humanize-korean · lesson-log · lesson-review · help), 에이전트 약 300회(45개 중 32개). (1) 설치 범위는 사용자 범위 유지 — humanize 가 모든 프로젝트에서 필요하고, 좁히면 홈컴퓨터의 다른 프로젝트에서 humanize 가 사라진다. 대신 세션 시작 안내를 줄였다(브랜치·커밋 제거, `production/` 없는 곳에서는 트랙을 세션 시작 때 묻지 않음). (2) 스킬 8개 deprecated(`disable-model-invocation`, v0.7.0 삭제). 안 불린 86개 중 나머지는 카탈로그 단계·진입점이거나 남는 것이 다음 단계로 권해서 남겼다. `team-*` 는 스킬 목록 잘림으로 0회를 믿을 수 없다. 미사용 에이전트 13개는 전부 남는 스킬의 라우팅 대상이라 표시하지 않았다 — 구현 계열은 Codex 위임(7bc90dd·ff3c51f)과 겹치므로 `dev-story` 라우팅을 정리할 때 다시 본다. (3) humanize 는 맥북의 사용자 범위 사본(vendor/im-not-ai 심볼릭 링크 7개)을 떼어 플러그인 판으로 통일했다. 되돌릴 목록은 `~/.claude/vendor/im-not-ai-unlinked-2026-11-15.txt`. 남은 일: `skillListingBudgetFraction` 은 두 기기 모두 미설정 — 사용자 settings 변경이라 사장님 결정 대기. 맥북의 경로 없는 StarDiver 0.6.2 설치 기록 2건은 CLI 로 못 지워 그대로 둔다(로드되지 않음).

<details><summary>audit.py — 맥북에서 시험 완료 (2026-11-15)</summary>

```python
import json, pathlib, collections, re
home = pathlib.Path.home() / ".claude"
P, cmd = "claude-code-studios:", re.compile(r"<command-name>/?(claude-code-studios:[^<]+)</command-name>")
use, month, proj_n, sess = collections.Counter(), collections.Counter(), collections.defaultdict(collections.Counter), collections.Counter()
for f in (home / "projects").glob("*/*.jsonl"):
    p = f.parent.name; sess[p] += 1
    for line in f.open(encoding="utf-8", errors="replace"):
        if P not in line: continue
        try: o = json.loads(line)
        except ValueError: continue
        hits = cmd.findall(line) if o.get("type") == "user" else []
        for c in (o.get("message") or {}).get("content") or []:
            if isinstance(c, dict) and c.get("type") == "tool_use":
                i = c.get("input") or {}
                s = str(i.get("skill") or i.get("subagent_type") or "")
                if s.startswith(P): hits.append(("skill:" if c.get("name") == "Skill" else "agent:") + s[len(P):])
        for h in hits:
            h = h if h.startswith(("skill:", "agent:")) else "slash:" + h[len(P):]
            use[h] += 1; month[o.get("timestamp", "")[:7]] += 1; proj_n[p][h] += 1
print("months", sorted(month.items()))
print("used", use.most_common())
print("sessions vs studio calls per project:")
for p, n in sess.most_common(): print(f"  {n:4d} sessions  {sum(proj_n[p].values()):4d} calls  {p}")
reg = json.load(open(home / "plugins/installed_plugins.json"))["plugins"]
for k, v in reg.items():
    if "studios" in k:
        for e in v: print("install", k, e.get("scope"), e.get("version"), e.get("projectPath"), pathlib.Path(e.get("installPath", "")).exists())
s = home / "settings.json"
print("skillListingBudgetFraction in user settings:", "skillListingBudgetFraction" in (s.read_text(encoding="utf-8") if s.exists() else ""))
```

</details>

- **홈컴퓨터 결과** (2026-11-15, `python -I audit.py` exit 0 · 저장소 밖 임시 위치에서 실행):

```text
months [('', 24), ('2026-09', 42), ('2026-10', 42), ('2026-11', 40)]
used [('agent:game-designer', 17), ('agent:humanize-monolith', 13), ('agent:lead-programmer', 11), ('agent:art-director', 10), ('skill:humanize-korean', 10), ('agent:producer', 9), ('agent:technical-director', 8), ('agent:community-manager', 8), ('agent:technical-artist', 7), ('agent:creative-director', 6), ('agent:product-manager', 5), ('agent:ux-designer', 5), ('skill:lesson-log', 5), ('agent:narrative-director', 4), ('agent:level-designer', 4), ('agent:world-builder', 4), ('agent:humanize-diagnostician', 3), ('agent:systems-designer', 3), ('agent:writer', 3), ('agent:analytics-engineer', 2), ('agent:growth-engineer', 2), ('agent:ui-programmer', 2), ('agent:live-ops-designer', 1), ('agent:humanize-finalizer', 1), ('agent:security-engineer', 1), ('agent:mobile-engineer', 1), ('skill:help', 1), ('agent:performance-analyst', 1), ('agent:audio-director', 1)]
sessions vs studio calls per project:
    75 sessions    13 calls  C--Projects-Lectures
    61 sessions     0 calls  C--Projects-soloforge-web
    44 sessions     0 calls  D--StarDiver-Captures-Lecture-Insights-1017
    41 sessions     0 calls  C--StarDiver-wt-hero-recruit-identity-1017
    31 sessions    52 calls  c--StarDiver
    19 sessions     0 calls  C--StarDiver-wt-claude-tutorial-card-1017
     8 sessions     0 calls  C--Projects-StarDiver-wt-relay-prototype-1024
     8 sessions     0 calls  C--StarDiver-wt-lecture-insights-1017
     5 sessions     0 calls  C--claude-code-studios
     5 sessions     0 calls  C--StarDiver-wt-hero-shield-finish-1017
     4 sessions     1 calls  C--Projects-StarDiver
     3 sessions     6 calls  C--MartRush
     3 sessions     0 calls  C--StarDiver-wt-boss-demo-policy-1019
     2 sessions    17 calls  C--Projects-ReviewSupporter
     2 sessions     8 calls  C--Projects-ZZZ-Project
     2 sessions     0 calls  C--StarDiver-wt-card-tail-sortie-input-1018
     2 sessions     0 calls  C--StarDiver-wt-claude-no-heal-run-1017
     2 sessions     0 calls  C--StarDiver-wt-final-death-growth-sortie-1019
     2 sessions     0 calls  C--StarDiver-wt-first-departure-repair-1019
     2 sessions     0 calls  C--StarDiver-wt-natural-first-card-1019
     2 sessions     0 calls  D--StarDiver-Captures-Core-Identity-Design-1023
     2 sessions     0 calls  G------------Develrocket-Students-Manager
     1 sessions     0 calls  C--Cannon-Kingdom
     1 sessions     0 calls  C--OpenClaw
     1 sessions     5 calls  C--Projects-AutoGameMarketing
     1 sessions    16 calls  C--Projects-Cannon-Kingdom
     1 sessions     0 calls  C--Projects-claude-code-studios
     1 sessions    16 calls  C--Projects-Jodalchung
     1 sessions     0 calls  C--Projects-MartRush
     1 sessions     0 calls  C--Projects-MartRush--claude-worktrees-inspiring-bhabha-ff1fc5
     1 sessions     0 calls  C--Projects-MartRush--claude-worktrees-nervous-volhard-1de6a7
     1 sessions     0 calls  C--Projects-Moro
     1 sessions     8 calls  C--SnapLock
     1 sessions     0 calls  C--StarDiver-wt-adopted-supply-logo-link-1018
     1 sessions     0 calls  C--StarDiver-wt-claude-boss-achievement-1017
     1 sessions     0 calls  C--StarDiver-wt-claude-full-supply-1017
     1 sessions     0 calls  C--StarDiver-wt-claude-progression-1017
     1 sessions     0 calls  C--StarDiver-wt-claude-run-return-1017
     1 sessions     0 calls  C--StarDiver-wt-claude-run-return-input-1017
     1 sessions     0 calls  C--StarDiver-wt-demo-save-isolation-1019
     1 sessions     0 calls  C--StarDiver-wt-lobby-first-outdoor-1019
     1 sessions     0 calls  C--StarDiver-wt-natural-hero-link-1019
     1 sessions     0 calls  C--StarDiver-wt-new-slot-entry-input-1018
     1 sessions     0 calls  C--StarDiver-wt-node-menu-resume-1019
     1 sessions     0 calls  C--StarDiver-wt-quit-menu-two-lifetimes-1019
     1 sessions     0 calls  C--StarDiver-wt-quit-save-guard-1018
     1 sessions     0 calls  C--StarDiver-wt-quit-save-ui-input-1018
     1 sessions     0 calls  C--StarDiver-wt-support-upgrade-copy-1017
     1 sessions     0 calls  C--StarDiver-wt-support-upgrade-input-1017
     1 sessions     6 calls  C--Users-dawn8-AppData-Local-Claude-Data-claude-pzs8sxrjxfjjc-scratch-workspaces-09d8e2d4-7a81-47ec-98fc-9e98e3977ca7-9c6f5be1-eddb-4e98-a0a7-2ab1b2bba9b2-scratch-2026-11-01-9a86c6
     1 sessions     0 calls  C--Users-dawn8-AppData-Roaming-Claude-scratch-workspaces-09d8e2d4-7a81-47ec-98fc-9e98e3977ca7-9c6f5be1-eddb-4e98-a0a7-2ab1b2bba9b2-scratch-2026-09-21-75a1d1
     1 sessions     0 calls  C--WhereMyTokens
     1 sessions     0 calls  D--StarDiver-Captures-Card-Combat-Return-1017
     1 sessions     0 calls  D--StarDiver-Captures-CLI-Allocation-1017
     1 sessions     0 calls  D--StarDiver-Captures-CLI-Use-1017
     1 sessions     0 calls  D--StarDiver-Captures-Core-Direction-1024
     1 sessions     0 calls  D--StarDiver-Captures-Core-Flow-Gap-1018
     1 sessions     0 calls  D--StarDiver-Captures-Core-Loop-Council-1023
     1 sessions     0 calls  D--StarDiver-Captures-Core-Loop-Reconstruction-1023
     1 sessions     0 calls  D--StarDiver-Captures-Core-Loop-Scenarios-1024
     1 sessions     0 calls  D--StarDiver-Captures-Fast-Decision-Council-1017
     1 sessions     0 calls  D--StarDiver-Captures-First-Departure-Rollback-1019
     1 sessions     0 calls  D--StarDiver-Captures-Hero-First-Link-1017
     1 sessions     0 calls  D--StarDiver-Captures-Hero-Outdoor-Flow-1017
     1 sessions     0 calls  D--StarDiver-Captures-Hold-Cleanup-File-1017
     1 sessions     0 calls  D--StarDiver-Captures-Hold-Rules-1017
     1 sessions     0 calls  D--StarDiver-Captures-Hopper-Contact-Clearance-1017-tail-analysis
     1 sessions     0 calls  D--StarDiver-Captures-Hopper-Grounding-Followup-1017
     1 sessions     0 calls  D--StarDiver-Captures-PM-Next-Boundary-1018
     1 sessions     0 calls  D--StarDiver-Captures-PM-R02-Demo-Build-Readiness-1019
     1 sessions     0 calls  D--StarDiver-Captures-Tutorial-Input-Focus-1017
install claude-code-studios@game-studios user 0.6.7 None True
install claude-code-studios@game-studios project 0.6.7 C:\StarDiver True
install claude-code-studios@game-studios project 0.6.7 C:\Projects\StarDiver True
skillListingBudgetFraction in user settings: False
```

## 2026-11-27 · 출처: 이 저장소 세션 (에이전트 플레이 QA 설계 회의 + 스파이크)
- **무슨 일**: 사장님이 «ARTEL 서비스를 쓰려는 게 아니라 독립 솔루션을 만들려는 것»이라고 정했다. ARTEL(artel.kr, Unity 게임 QA 에이전트)은 **개념만** 참고한다. 서버·CLI·플러그인은 AGPL-3.0이므로 코드·스킬 문구는 열지도 베끼지도 않는다. 기술 디렉터와 QA 리드 회의로 정한 설계는 아래와 같다.
  - 게임 쪽 진입점은 C# 함수 하나 `Bridge.Handle(json) → json`이다. 대화형 실행은 `hera-agent-unity exec`로 에디터 플레이 중에 호출하고, CI 리플레이는 PlayMode 테스트가 직접 호출한다(LLM 없음).
  - 배포는 소스 패키지 `templates/unity/agent-qa/`를 게임의 `Packages/com.ccs.agent-qa/`로 복사하는 방식이다. asmdef `defineConstraints: ["AGENT_QA"]`로 릴리스 빌드에서 빠진다. split 프로젝트에서는 설치를 Codex가 맡는다.
  - 스킬은 `/qa-play` 하나만 만든다. TC는 `production/qa/cases/TC-*.md`(필드: scene·precondition·steps·expected·oracle·source·status), 실행 기록은 `production/qa/agent-runs/<날짜>-<TC>/`(result·steps·실패 스크린샷 최대 3장·review.md), 리플레이 스크립트는 `tests/agent-qa/*.json`(동사 click·press·call·wait_until·expect·checkpoint, 루프 없음, wait 30초·전체 300초 상한)에 둔다.
  - 판정은 브리지가 평가한 `expect`만 인정한다. 에이전트가 쓴 «통과»는 판정이 아니다. exit 0 통과 · 1 사람 확인 필요 · 2 실패 · 3 실행 불가. TC 승인과 run 검토는 사람이 한다. 명령마다 `id`를 붙여 재시도해도 같은 입력이 두 번 들어가지 않게 한다.
  - 연결: qa-plan이 TC를 파생하고, team-qa Phase 6이 먼저 돌리고, story-done이 exit code를 읽고, bug-report는 실패 스텝으로 초안을 쓴다. smoke-check·playtest-report와는 겹치지 않게 한다.
- **스파이크 결과** (2026-11-27, 버리는 프로젝트 `D:\Spikes\agent-qa-spike`, Unity 6000.6.8f1, 새 Input System 전용 `activeInputHandler: 1`, hera connector-0.3.0, CLI v0.3.25):
  - L1 «플레이 중 exec로 런타임 상태 읽기»: **PASS.** `OK play 353 True t=1.44` → 3초 뒤 `OK play 1265 True t=5.04`. 런타임 어셈블리(`Assembly-CSharp`)의 static 값이 증가했고 플레이도 끊기지 않았다.
  - 가상 키보드(`InputSystem.AddDevice<Keyboard>` + `QueueStateEvent`)로 `<Keyboard>/space` InputAction 발동: **Game 뷰에 포커스가 있으면 PASS**(performed 0→1→2→3, device=AgentQA). **Scene 뷰에 포커스가 있으면 FAIL**(3에서 그대로). `editorInputBehaviorInPlayMode = AllDeviceInputAlwaysGoesToGameView`나 `backgroundBehavior = IgnoreFocus`로 바꿔도 FAIL이었다. `hera-agent-unity manage_editor focus --type GameView`로 포커스를 되돌리면 다시 PASS(3→4). → **브리지는 입력을 넣기 전에 Game 뷰 포커스를 강제해야 한다.**
  - `ScreenCapture.CaptureScreenshot`: **PASS.** 플레이 중 1920×1080 PNG가 생성됐다.
  - 함정 1: hera `exec`는 기본으로 `APPROVAL_REQUIRED`(risk_class arbitrary_code)를 돌려준다. 스파이크에서는 `--yes`로 넘겼다. `/qa-play`에서 승인을 어떻게 처리할지는 정해야 한다.
  - 함정 2: `InputSystem.GetDevice<T>(string)`의 문자열은 이름이 아니라 usage다. 이름으로 찾으려면 `InputSystem.devices`를 돌아야 한다.
  - 함정 3: `EditorApplication.Exit` 호출은 `OPERATION_OUTCOME_UNKNOWN`을 돌려준다(응답 전에 에디터가 종료됨). 프로세스가 사라진 것으로 종료를 확인했다.
  - 확인하지 않은 것: PlayerInput 컴포넌트·컨트롤 스킴이 가상 장치를 받아들이는지, URP 프로젝트, 마우스·UI 레이캐스트 클릭, 구 Input Manager 프로젝트.
- **제안**: L1(브리지·snapshot·UI 클릭·expect·`/qa-play`·리플레이 러너)을 진행할 수 있다. 입력 주입 앞에 Game 뷰 포커스 단계를 필수로 넣는다. 다음 스파이크는 PlayerInput·URP(StarDiver 복사본)다.
- **상태**: 반영됨 (e6fd66f) — L1: 브리지·`/qa-play`·`scripts/agent_qa.py`·PlayMode 리플레이. 별도 리뷰 결함 8건 반영 후 스파이크 프로젝트에서 재실측. 남은 것: L2(`press` 키 입력 — 입력 전 Game 뷰 포커스 필수, `call` 게임 함수), PlayerInput·URP·TextMeshPro 미검증, hera `exec` 승인은 드라이버가 고정 호출에 한해 `--yes` 로 넘긴다 · L2 반영 (1ff2552, PR #8) — `press`·`call` 구현. 2026-12-01 스파이크 실측: call·press(Scene 뷰 포커스 상태에서도 브리지가 같은 호출 안에서 재포커스)·PlayerInput Jump·TMP·리플레이 Test Runner 4/4 통과. 남은 것: URP, 게임패드·마우스, 배치모드 press, `FindType` 의 `AppDomain.GetAssemblies()` 경고(UAC0005)

## 2026-12-16 · 출처: 매일 CCS 반영 후보 보고 (12-09~12-16 커밋 300건, PR 본문)
- **무슨 일**: 다른 프로젝트 작업 기록을 훑어 후보 7건을 골랐다. ① 세션 로그가 프로젝트 저장소에 섞임(배찌네 떡볶이 «gitignore: 플러그인 세션 기록 폴더 제외», ZZZ «hook 로그가 잘못 들어간 것 빼기») ② Lectures 지침 하네스(`production/harness-daily/`) ③ ZZZ #196 에디터 배치모드 봇 ④ ZZZ #199·#224 소스 잘라 쓰는 검사기가 병합마다 깨짐 ⑤ AutoGameMarketing PR #1 쓰는 쪽을 나눈 지시함·현황 ⑥ AutoGameMarketing 주간 한도 0% 동안 예약 4건 실패 ⑦ ZZZ 매일 코드 리뷰와 하루 $8 상한.
- **제안**: 일곱 건 모두 반영(마스터 2026-12-16 «모두 반영해»). 각 후보에 같이 보고한 위험(①끄는 법 ②사람 확인 ⑦비용 게이트)까지 처리.
- **상태**: 반영됨 (e7e57a9) — v0.6.14. ①은 `hooks/lib/session-log-dir.sh`, 있는 `.gitignore` 를 덮지 않는 것이 opt-out. ②는 사람이 고르는 것이 기본이고 `## 결정 권한` 위임 때만 바로 반영. ③⑦은 문서(스크립트는 프로젝트 쪽에 둔다 — 이 저장소는 표준 라이브러리만). 상세는 CHANGELOG v0.6.14

## 2026-12-16 · 출처: 매일 CCS 반영 후보 보고 저녁 회차 (ZZZ #238)
- **무슨 일**: 램프볼 내부 테스트·TestFlight 빌드에 실제 광고 단위가 들어 있어, 팀이 시험 삼아 누른 광고가 무효 트래픽으로 잡힐 수 있었다. 빌드 옵션으로 광고 단위만 테스트용으로 바꾸고, 결과물에서 테스트/실제를 판별하는 검사기를 붙였다.
- **제안**: 출시·런치 체크리스트에 광고 단위 확인. 같은 회차 후보 I(엔진 임포트 뒤 음량·사람 청취)는 마스터가 반영하지 않기로 했다.
- **상태**: 반영됨 (0b17651) — v0.6.15

## 2026-12-17 · 출처: 매일 CCS 반영 후보 보고 저녁 회차 (ZZZ #261·#254·#272 → #274·#277)
- **무슨 일**: 새 타이틀 배경·비스듬한 돌판·캠프 장식이 게임 화면에서 이전보다 못해 보여 하루 만에 되돌렸고, 프로젝트 원칙에 «화면에서 전보다 못하면 넣지 않는다»가 들어갔다.
- **제안**: 그림 교체 시 같은 화면 전후 캡처를 사람이 비교. 같은 회차 K(세이브 복원 전 에디터 정지 확인)·L(엔진 업그레이드 확인 항목)은 마스터가 반영하지 않기로 했다.
- **상태**: 반영됨 (1b6011c) — v0.6.16

## 2026-12-19 · 출처: 매일 CCS 반영 후보 보고 저녁 회차 (ZZZ #307)
- **무슨 일**: 작업 폴더마다 새로 생기는 `PackageManagerSettings.asset` 에 scoped registry 가 없어 에디터를 열 때 «Importing a scoped registry» 창이 떴고, hera 가 `blocked_by_dialog` 로 멈췄다. 에디터를 열기 전에 템플릿으로 채워 해결했다.
- **제안**: 무인 실행 전에 창을 띄우는 설정을 미리 채운다. 같은 시기 후보 M(에디터 빌려 쓰기 대기 줄)·N(서브셋 글꼴 누락 검사)은 아직 마스터 답을 기다린다.
- **상태**: 반영됨 (7d53497) — v0.6.17

## 2026-12-21 · 출처: 매일 CCS 반영 후보 보고 저녁 회차 (ZZZ #314)
- **무슨 일**: ZZZ 의 CLAUDE.md·AGENTS.md 에 11월 역할 분담과 옛 계정 정보가 그대로 남아 있었다. CLAUDE.md 를 본문으로, AGENTS.md 는 가리키기+요약으로 바꿨다. CCS 는 "두 파일 같은 내용"을 규칙으로 두고 있어 반대 방향이었다.
- **제안**: 본문은 CLAUDE.md 하나. 마스터 «걱정되는 점 확인하고 반영해» — 확인 결과 Codex 는 AGENTS.md 링크를 따라가지 않고(가져오기 문법 없음), Claude Code 는 CLAUDE.md 가 있으면 AGENTS.md 를 읽지 않는다. 그래서 cli_agent.py 가 Codex 프롬프트 앞에 CLAUDE.md 를 먼저 읽으라는 줄을 붙이고, 기존 두 벌 프로젝트는 서로 다른 줄을 사람이 고르게 했다.
- **상태**: 반영됨 (4f126b2) — v0.6.18

## 2026-12-18 · 출처: 매일 CCS 반영 후보 보고 저녁 회차 (ZZZ #299·#351·#386)
- **무슨 일**: 아이폰 빌드에서 서브셋 글꼴에 없는 일본어 8자·중국어 18자와 코드가 붙이는 기호가 깨져 보였다. 다시 만든 뒤 "누락 0"으로 확인했다.
- **제안**: /localize 에 서브셋 글꼴 누락 검사. 같은 회차 M(에디터 빌려 쓰기 대기 줄)은 마스터가 반영하지 않기로 했다(12-22).
- **상태**: 반영됨 (c1a0fbf) — v0.6.19

## 2026-12-22 · 출처: 매일 CCS 반영 후보 보고 저녁 회차 (AutoGameMarketing R-20261222-01)
- **무슨 일**: 협력사로 가는 메일이 다른 팀 명의로 읽힐 위험이 있어, 발송 직전에 실제 수신자와 새 본문의 소개·서명을 검사하는 `Tools/check_apm_mail.py` 를 만들고 모든 발송 경로에 걸었다.
- **제안**: 외부 발송은 R4, 직전 검사·못하면 초안. 같은 회차 R(CLI 실제 버전≠고정값 확인)은 마스터가 반영하지 않기로 했다(12-22).
- **상태**: 반영됨 (c1a0fbf) — v0.6.19

## 2026-12-24 · 출처: 매일 CCS 반영 후보 보고 저녁 회차 (ZZZ #427)
- **무슨 일**: 한 기계에 뜬 StarDiver 와 램프볼 에디터 사이로 플레이 명령이 엇갈려 들어갔다. 대상 없는 hera 호출은 응답하는 아무 에디터로 간다.
- **제안**: 브리지가 프로젝트 루트를 돌려주고 드라이버가 `--project` 와 비교.
- **상태**: 반영됨 (ffd1c9d) — v0.6.20

## 2026-12-24 · 출처: 매일 CCS 반영 후보 보고 저녁 회차 (AutoGameMarketing R-20261224-01~04)
- **무슨 일**: PR 6 운영 배포가 운영 폴더에만 있던 로컬 커밋과 7개 파일에서 충돌했다. 배포를 멈추고 격리 복사본에서 양쪽을 살려 합친 뒤, 파일별 결과·테스트·DB 백업을 보고하고 새 승인 후 배포했다.
- **제안**: 배포 충돌 순서와 멈출 조건, 그리고 원인인 운영 폴더 직접 커밋 금지(긴급 수정은 바로 저장소로). 마스터 12-24 «반영햐».
- **상태**: 반영됨 (ffd1c9d) — v0.6.20

## 2026-12-25 · 출처: 매일 CCS 반영 후보 보고 저녁 회차 (AutoGameMarketing 6f22896·8e27576)
- **무슨 일**: 발송 직전 검사(Q, v0.6.19)를 넣은 뒤에도 명의가 틀린 메일이 두 번 나갔다. 로컬 기록에 발송 호출도 검사 실행도 없어 경로를 찾지 못했다.
- **제안**: 보낼 때마다 경로·검사 결과를 기록하고, 기록 없는 SENT는 우회 경로로 보고. 마스터 12-27 «반영해».
- **상태**: 반영됨 (a12912d) — v0.6.21
