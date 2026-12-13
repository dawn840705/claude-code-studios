# 3D 게임 작업별 담당 기준표 (참조, 2026-12-13)

**램프볼에는 쓰지 않는다.** 다음 3D 프로젝트를 시작할 때 꺼내 쓰려고 만든
참조 문서다. 규칙이 아니고, 표의 분담 대부분이 추정이다(§ 주의).

## 결론

3D 에서 Claude 가 모델을 직접 만드는 일은 거의 없다. 모양은 전용 생성 도구로
뽑고 사람이 다듬는다. Claude 가 맡는 건 두 가지다.

- 기준을 세우고 결과를 판정하는 일 — Opus
- Blender 와 엔진에서 돌릴 스크립트를 짜는 일 — Sonnet

Fable 은 3D 에서도 기본으로 쓰지 않는다. Opus 로 두 번 해도 원인을 못 찾은
렌더링·성능 문제에만 쓴다. 모델 고르는 기준 전체는
[`rules/thread-model.md`](../rules/thread-model.md).

## 런타임 역할과 맞추기

[`rules/runtime-modes.md`](../rules/runtime-modes.md) 의 12-12 배분(Claude = 계획·
기획·코드, Codex = 아트, Antigravity = 리뷰)은 그대로다. 이 표는 그 배분을 3D 로
옮긴 것이다.

- **스크립트는 코드라 Claude 몫이다.** 감량·UV·LOD·베이크 스크립트, 셰이더 노드
  설정, 뼈대 기본형 스크립트가 여기 든다.
- **에셋 자체는 아트라 Codex 와 사람 몫이다.** 컨셉 이미지, 플립북, 리그와 웨이트
  같은 결과물이다. `split` 모드에서 Codex 가 맡은 아트 경로는 Claude 스크립트가
  직접 쓰지 않는다. 스크립트를 넘겨 Codex 가 돌리게 하거나, 그 경로를 정할 때
  사용자와 다시 자른다.
- **3D 생성 도구(Meshy, Tripo 등)는 유료 호출이다.** 부르기 전에
  `/api-cost-gate` 를 거친다.
- 리뷰는 Antigravity 가 한다. 쿼터가 바닥나면 Claude 서브에이전트가 대신한다.

## 작업별 기준

| 작업 | 주로 맡길 곳 | Claude 모델 | 전용 도구 | 사람이 꼭 볼 것 |
|---|---|---|---|---|
| 컨셉·아트 기준 | Claude 문서 + Codex 그림 | Opus: 아트 바이블 / Sonnet: 에셋 명세·프롬프트 | Codex 이미지 | 스타일 확정 |
| 모델 초안 | 3D 생성 도구 | Sonnet: 의뢰·비용·분류 | Meshy, Tripo, Rodin, TRELLIS.2, Sloyd | 주인공급은 수리 필요 |
| 리토폴로지·UV·LOD | Blender + Claude(MCP) | Sonnet: 감량·UV·LOD·베이크 스크립트 | Blender | 캐릭터 관절 토폴로지 |
| 텍스처·재질 | 생성 도구 + 재질 도구 | Sonnet: 셰이더 노드·일괄 설정 | Substance 3D, ArmorLab 등 | 금속·유리·피부, 거칠기 맵 |
| 리깅 | 자동 리깅 도구 | Sonnet: 뼈대 기본형 스크립트 | AccuRIG, Mixamo, Meshy(네발) | 웨이트 페인팅 |
| 애니메이션 | 라이브러리·모캡 + Claude 코드 | Opus: 상태 설계 / Sonnet: 컨트롤러 코드 | Mixamo, ActorCore, Meshy API | 대기 동작만 보고 합격 금지 |
| 이펙트·셰이더 | Claude 코드 + Codex 이미지 | Opus: 새 효과·성능 / Sonnet: 변형·수치 | 엔진 VFX, 플립북은 Codex | 손맛 (추정, 출처 없음) |
| 엔진 연결 | Claude | Opus: 파이프라인 설계 / Sonnet: 임포트·프리팹·충돌 메시 | Unity / Unreal | 자동 충돌 메시·LOD 그대로 쓰지 않기 |
| 검수 | Claude 1차, 사람 최종 | Opus: 스크린샷 비평 / Fable: 막힌 문제만 | Blender MCP look, 엔진 캡처 | 3번 고쳐도 그대로면 사람이 봄 |

## 근거

- **3D 생성 도구 비교.** 결과물은 컨셉, 그레이박스, 검수를 거친 정적 소품까지가
  안전하다. 자동 리메시는 움직이는 캐릭터의 최종 토폴로지가 되지 못한다.
  https://wavect.io/blog/ai-3d-model-generators-game-development-2026.md
- **도구별 한계.** Tripo 는 쿼드로 출력해도 애니메이션용 루프가 보장되지 않고,
  Rodin 은 디테일이 높아도 토폴로지가 비효율적이다. Meshy 자동 리깅은 사람형과
  네발 짐승에 맞춰져 있다.
  https://wavespeed.ai/blog/3d-model-access/best-ai-tools-for-3d-game-assets/
- **크레딧 가격.** Rodin 20~35, Hunyuan 40, Tripo 60 크레딧. 판매사 자료이고,
  «후처리 없이 엔진에 바로 넣을 수 있다»는 주장은 다른 두 출처와 맞지 않아 쓰지
  않았다. https://www.3daistudio.com/blog/rodin-2-5-vs-tripo-vs-hunyuan-3d-comparison
- **텍스처.** NVIDIA Painkiller RTX 리마스터에서 AI 가 PBR 기본 맵을 일괄로
  만들었지만 금속·유리·피부와 조명은 사람이 맞췄다. «반복 작업의 80%를
  자동화했다»는 인터뷰 발언이고 측정값이 아니다.
  https://developer.nvidia.com/blog/how-painkiller-rtx-uses-generative-ai-to-modernize-game-assets-at-scale/
- **텍스처 도구 목록.** https://www.3daistudio.com/blog/best-ai-texture-and-pbr-generators-2026
- **리깅 도구.** AccuRIG 과 Mixamo 는 무료다. Tripo 판매사 글이다.
  https://www.tripo3d.ai/content/en/guide/the-best-accirig-vs-mixamo-tools
- **Blender MCP.** Claude 가 Python 을 써서 실행하고 look 도구로 화면을 확인한다.
  https://github.com/ahujasid/blender-mcp
- **잘하는 일과 못하는 일.** 장면 세팅, 일괄 작업, 셰이더 노드, 리그 기본형(약
  80%)은 잘한다. «주인공 캐릭터 만들어 줘»라고 하면 저폴리 임시 모델이 나오고,
  웨이트 페인팅은 사람이 해야 한다. 판매사 블로그다.
  https://www.strayspark.studio/blog/blender-mcp-ai-assisted-3d-modeling-step-by-step-2026
- **계획·실행·비평 분리 논문.** 에이전트 하나로 할 때보다 품질이 나았지만 세 번쯤
  반복하면 더 나아지지 않았다. 과제 세 개뿐인 작은 실험이고 모델은 GPT-4.1 이다.
  https://arxiv.org/html/2601.05016v1

## 주의

- **Hunyuan3D 라이선스.** 커뮤니티 라이선스는 한국·EU·영국을 적용 지역에서
  뺀다(wavect). 다른 출처는 «상용 가능»이라고 적어 서로 맞지 않는다. 국내에서
  상용으로 쓰기 전에 라이선스 원문을 확인한다.
- **Meshy meshy-7 지오메트리**는 2026-12-31 종료 예정이다(wavect). 도구 버전은
  프로젝트를 시작할 때 다시 확인한다.
- 출처 대부분이 도구를 파는 회사 블로그다. 독립된 벤치마크는 찾지 못했다.
- 3D 스크립트를 Codex 와 Claude 중 누가 더 잘하는지 비교한 공개 자료는 없다.
  표의 분담은 램프볼의 «코드는 Claude, 아트는 Codex»를 3D 로 옮긴 추정이다.
- 크레딧을 원화로 바꾼 금액은 [확인 필요]. 쓰기 전에 요금제 페이지를 본다.
