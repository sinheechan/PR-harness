---
name: "shc-harness"
description: "pro_review 관리실 사이트와 Claude를 잇는다. '/shc-harness 저장해줘'·'동기화'면 사이트 미반영 변경을 실제 스킬과 GitHub PR-harness 저장소에 반영하고, '/shc-harness 하네스이름'이면 그 하네스로 Phase 파일과 execute.py를 만들어 실행·검증."
---

# shc-harness — 관리실 ↔ Claude 연결

## 연결 정보
- 관리실: artifact slug `858b97f7-3b21-43b0-83f5-453642ef468f` (https://claude.ai/artifact/HVTrYa5btwH3NhkJhg5FbL)
- 컬렉션: `harnesses`, `mdfiles`(MD 탭: 하네스 원본 md 폴더, `{id, name, text}`), `stages`(단계 라이브러리 S1~S11), `skills`, `templates`, `docs`, `errors`, `changes`, `runs`
- **하네스 구조**: `project`(목표·성공 기준·데이터·제외 = PRD), `profile`, `rules`, `flow`. flow 항목은 `stage`와 **바꾼 칸만**(out·check·skills) 들고 있고, 없는 칸은 `stages/st-S번호`의 값을 쓴다. 해석은 `make_phases.resolve`가 한다(사이트도 같은 규칙).
- GitHub: `sinheechan/PR-harness` (관리실 전체를 파일로 내보내는 저장소)
- 도구: `mcp__claude-artifacts__db_list`, `db_get`, `db_write`. 지연 로딩이면 ToolSearch `select:`로 셋을 한 번에 불러온다.
- 도구가 없는 대화(폐쇄망 PC 등)면 "이 대화에서는 관리실을 읽을 수 없어요" 한 줄 알리고 멈춘다.

## 모드 1 · 저장 ("저장해줘", "동기화", "반영해줘")
0. **계정 → 관리실 맞추기** (먼저 한다)
   - 계정 스킬 목록: 세션 스킬 동기화 폴더의 `manifest.json`(보통 `~/.claude/skills/synced/*/manifest.json`)에서 `source`가 `plugin`인 것 = 희찬이 직접 만든 스킬. 파일이 없으면 이 세션의 사용 가능 스킬 목록에서 shc-·희찬 스킬을 본다.
   - 관리실 `skills`에 같은 name이 없으면 추가: `db_write set skills/sk-{name}` `{id, name, desc, origin:'Claude 계정 스킬', status:'사용 중', updated:지금}`. desc는 SKILL.md description을 한국어 한 줄로 줄인 것. pass는 SKILL.md에 `## 통과 조건`이 있을 때만 그 내용.
   - 이어서 `changes`에 `{id:'ch-시각', at, kind:'skills', action:'추가', name, ref, parts:['계정에서 가져옴'], synced:true}`를 남긴다.
   - 단, `changes`에 그 이름의 **삭제** 기록이 있으면 다시 넣지 않는다(사이트에서 일부러 지운 것). 보고 표에 "계정에서 직접 지울 것"으로 적는다.
   - 이미 있는 스킬의 설명·통과 조건은 계정 쪽으로 덮어쓰지 않는다(사이트가 기준).
1. `db_list changes`로 `synced`가 false인 것만 모은다. 없어도 0단계에서 바뀐 게 있으면 5단계(저장소 갱신)는 한다. 둘 다 없으면 "반영할 변경이 없어요"로 끝.
2. 같은 대상(kind+ref)은 가장 최근 것만 남긴다. 추가 뒤 삭제면 둘 다 반영할 일 없음으로 처리.
3. 종류별 처리:
   - **스킬 추가**: `db_get skills/{ref}`로 이름·설명·통과 조건을 읽는다. 계정에 같은 이름 스킬이 없으면 `propose_skills`(new)로 SKILL.md 초안을 낸다. 본문은 설명 + `## 통과 조건` 섹션. 초안이라고 알린다.
   - **스킬 수정**: 계정에 그 스킬이 있으면 현재 SKILL.md를 먼저 읽고, 바뀐 항목만 `edits`로 낸다(improvement). 통과 조건은 `## 통과 조건` 섹션을 추가·교체, 설명 변경은 description만. 나머지 본문은 건드리지 않는다. 계정에 없으면 추가처럼 처리.
   - **스킬 이름 변경**(`prev` 있음): 계정 스킬 이름은 못 바꾼다. 새 이름으로 초안을 내고, 옛 스킬은 설정의 스킬 메뉴에서 직접 지우라고 안내.
   - **스킬 삭제**: 계정 스킬은 지울 수 없다. 설정의 스킬 메뉴에서 지우라고 안내.
   - **하네스·프롬프트 양식·DOCS**: 실제로 고칠 파일이 없다. 모드 2가 매번 최신 내용을 읽으니 "다음 작업부터 반영"으로 표시만 한다.
4. `propose_skills`는 한 번에 3개까지. 남은 건 synced로 바꾸지 않고 "다음에 이어서"로 알린다.
5. **GitHub 저장소 갱신** (아래 "저장소 갱신" 절차). 실패해도 6·7은 한다.
6. 처리한 changes는 `db_write` merge로 `{synced:true, syncedAt:지금}`. ifVersion은 `db_list` 결과의 version을 쓴다. 저장소 갱신에 실패했으면 changes에 `{repo:false}`도 함께 적어 다음 실행 때 저장소만 다시 맞춘다.
7. 결과를 표로 보고: 대상 | 바뀐 것 | 처리. 이어서 커밋 링크(또는 실패 이유) 한 줄. 저장 카드는 "카드를 띄웠어요"까지만 말하고 저장됐다고 하지 않는다.

## 저장소 갱신 (모드 1의 5단계)
파일 내용은 손으로 쓰지 않고 `scripts/export.py`로 만든다(매번 같은 모양, 삭제도 반영).
구조: `harnesses/`·`skills/`·`prompts/`·`docs/` 아래 항목마다 폴더 하나와 README.md. 루트와 각 폴더 README.md에 목록 표가 있고, 이름을 누르면 그 항목 폴더로 간다.
1. 관리실 전체를 **매번 새로** 읽는다(앞서 읽은 값 재사용 금지): `db_list`로 `harnesses`·`mdfiles`·`stages`·`skills`·`templates`·`docs`·`errors`·`changes`를 nextCursor 끝까지. 각 문서는 `data`에 `id`를 넣어 새 빈 작업 폴더의 `dump.json`에 `{"harnesses":[…],"mdfiles":[…],"stages":[…],"skills":[…],"templates":[…],"docs":[…],"errors":[…],"changes":[…]}`로 저장한다.
2. 저장소를 붙인다: `mcp__claude-code-remote__add_repo`(owner `sinheechan`, repo `PR-harness`, access `push`). 결과가 알려준 방법으로 같은 작업 폴더에 clone한다.
   - 저장소가 없거나 권한이 없다는 답이면: "GitHub에 빈 저장소 sinheechan/PR-harness를 만들거나 Claude GitHub 권한을 확인해 주세요" 한 줄 알리고, 3을 임시 폴더에 돌려 결과를 zip으로 보내준 뒤 저장소 단계를 끝낸다.
   - add_repo나 셸이 없는 대화면 저장소 단계는 건너뛰고 그렇다고 한 줄 알린다.
3. `python3 -I 스킬폴더/scripts/export.py dump.json 저장소폴더 --synced-at "YYYY-MM-DD HH:MM" --account-skills 동기화폴더`(지금 시각, 0단계의 manifest.json이 있는 폴더). 계정 스킬 원본(SKILL.md·부속 파일)이 `skills/이름/`에 함께 들어간다. 폴더를 못 찾으면 옵션 없이 돌린다.
4. `git -C 저장소폴더 status --porcelain`이 비어 있으면 "저장소는 이미 최신"으로 끝.
5. 바뀐 게 있으면 `git add -A` → 커밋 → 기본 브랜치에 `git push`. 커밋 메시지 첫 줄은 `sync: ` + 이번 변경 요약(예: `sync: 스킬 수정 shc-ponytail 외 2건`), 세션이 정한 attribution 줄이 있으면 붙인다.
6. push가 거절되면(원격이 앞서 있음) `git pull --rebase` 한 번 후 다시 push. 그래도 안 되면 멈추고 알린다. force push는 하지 않는다.

## 모드 2 · 하네스 적용 ("/shc-harness 하네스이름")
하네스는 관리실 MD 탭에 둔 md 파일에서 가져와 만든다(하네스 추가 = MD 목록에서 검색·선택). md는 저장소 `md/`에도 그대로 올라간다. 하네스의 `mdId`가 원본 md를 가리킨다. 라이브러리에 없는 단계(W1 등)는 md에 적은 산출물·검증만 쓴다.

1. `db_list harnesses`에서 name이 맞는 하네스를 찾는다. 없으면 이름 목록을 보여주고 묻는다.
2. rules 중 `ref`가 있는 것은 `templates`에서 text를 읽어 채운다. `db_list stages`로 단계 라이브러리를 읽는다. PRD는 하네스 `project`가 기준이고, `doc`이 연결돼 있으면 빈 칸만 `docs/{doc}`으로 채운다. 둘 다 비어 있으면 PRD를 지어내지 않고 하네스의 프로젝트 칸을 채우라고 알린다. **폴더는 md `# 폴더`에 적은 트리만 만든다(기본 폴더 없음)**. 형식은 `폴더` / `ㄴ 하위 # 설명`(두 칸 들여쓰기마다 한 단계), 확장자가 있으면 파일이다. .md·.txt 파일은 설명 한 줄을 넣어 만들고 다른 파일은 PRD 트리에만 둔다. 단계 산출물 경로의 폴더(예: pip_result/S1)와 단계 md의 `- 폴더:`는 함께 만든다.
3. **실행 준비** (셸이 있을 때. 없으면 4로 가고, 검증은 말로만 한다고 알린다)
   - 작업 폴더 = 지금 작업 중인 프로젝트 루트(모르면 한 번 묻는다). 작업명 = 사용자가 준 이름, 없으면 PRD 이름을 영문·숫자 슬러그로.
   - 새 빈 임시 폴더에 `bundle.json` = `{"harness": 하네스 data, "agent": mdfiles/agent의 text(없으면 null), "stages": stages 컬렉션 data 목록, "version": "하네스 문서 version · updatedAt", "doc": DOCS data 또는 null, "skills": skills 컬렉션 data 목록}`. version은 관리실 원본 버전이라 phases.json에 남아, 어느 하네스 버전으로 돌린 결과인지 추적된다.
   - `python3 -I 스킬폴더/scripts/make_phases.py bundle.json 작업폴더 작업명` → md에 적은 폴더·파일, `phases/작업명/`(PRD.md·phases.json·status.json·Phase별 md), `scripts/`(execute.py·harness_checks.py·harness_guard.py), `.claude/settings.json` hook이 생긴다. 이미 있다고 하면 이어서 진행할지, `--force`로 새로 만들지 묻는다.
   - hook(보호 파일 수정 막기, 검증 전 멈춤 방지)은 Claude Code에서만 걸린다. 적용이 안 되면 세션을 다시 시작하라고 알린다. 보호 파일은 사람이 직접 고친다.
4. 규칙·폴더·플로우·스킬 주입·통과 조건을 이번 대화의 작업 규칙으로 따르고, Phase를 하나씩 진행한다(작업 폴더에서):
   - 시작: `python3 scripts/execute.py 작업명 start N` → Phase md의 "## 계획"을 채우고, 그 단계에 주입된 스킬과 지시를 적용해 작업한다.
   - 끝: `python3 scripts/execute.py 작업명 check N`. **통과는 이 명령이 종료 코드 0일 때만**이다. 스킬 통과 조건(글)은 Claude가 따로 점검해 한 줄로 보고한다.
   - 단계마다 검증 칸 기본값은 `python3 scripts/harness_checks.py S번호`. 단계별 주 산출물·같이 낼 증빙·자동 검사·사람 판단 항목은 `harness_checks.py`의 SPEC(단계별 검수표)이 정하고, make_phases.py가 Phase md의 `## 검수표`에 그대로 적는다. Phase를 시작하면 검수표부터 읽고 "같이 낼 것"까지 만든다. "있으면 좋은 것"은 선택이다. S0은 S1 문제정의서에 합쳐졌다.
   - **결과는 모두 `pip_result/S번호/`에 둔다** (make_phases.py가 단계별 폴더를 만든다). 문서·리포트·증빙·설정 JSON이 여기 들어가고, 코드(src/·serve/·monitoring/)와 데이터(data/raw·interim·splits)는 import·재현 때문에 제자리에 둔다.
   - 단계 기본 검사가 읽는 설정도 그 단계에서 만든다: S3 `pip_result/S3/schema.json`·`cleaning.json`(produced_by 재실행으로 행 수 재현 확인), S4 `pip_result/S4/split.json`·`eval.json`, S6·S7 `pip_result/S6/metrics.json`(produced_by 스크립트가 쓴 값만), S8 `pip_result/S8/smoke.json`. 형식은 SPEC에 있다.
   - **S11 보고서 작성**: `python3 scripts/make_report.py`가 pip_result/S*/ 파일을 읽어 `pip_result/S11/report.html`(HTML 한 파일, 표준 라이브러리만)를 만든다. S0(목적)부터 단계 순서로, 모든 절이 같은 틀(한 일·결과·산출물·확인할 점)과 같은 말투를 쓴다. 숫자는 파일 값만 옮기고 없으면 '확인 안 됨'. 보고서는 손으로 다시 쓰지 않는다(바꾸려면 앞 단계 산출물을 고치고 다시 생성).
   - 결과 보고 끝에 "직접 확인할 3곳"(S3 정제 후 행 수·S6 최종 run·S8 일치율)을 `python3 scripts/harness_checks.py spot` 숫자로 붙인다. 사람이 이 세 곳만 직접 본다.
   - S4를 통과하면 분할·지표 설정이 잠긴다. 바꿔야 하면 멈추고 사용자에게 이유를 말한다(사용자가 locks.json을 지우고 S4부터 다시).
   - 실패면 고칠 수 있는 건 고치고 check를 다시 돌린다. 두 번 실패하면 멈추고 출력 끝부분과 이유를 알린다. 결과는 Phase md "## 결과"에 붙인다.
   - 폴더는 정해진 구조만 쓰고, 새 폴더가 필요하면 먼저 묻는다.
5. 끝나거나 멈추면 `python3 scripts/execute.py 작업명 report` 출력을 그대로 코드 블록으로 보여준다. 숫자를 손으로 고치거나 지어내지 않는다. 이어서 `report --json` 결과를 관리실 `runs`에 남긴다: `{id:'run-시각', hid, at, task, phases, done, first, tries, note}`.
6. 우선순위: 사용자의 지금 지시 > **프로젝트 루트 `Agent.md`(최상위 규칙)** > 하네스 규칙·주입 지시 > 스킬 기본 동작. Agent.md 원본은 관리실 MD 탭의 `mdfiles/agent`이고, make_phases.py가 프로젝트 루트 `Agent.md`로 쓴다(원래 다른 Agent.md가 있었으면 `Agent.project.md`로 보존해 그다음에 읽는다). 관리실에 없으면 기본본을 만든다. `execute.py start`가 Phase마다 내용을 출력하니 매번 읽고 따른다. Claude는 Agent.md를 고치지 않는다(hook이 막음).
7. check 실패, 통과 조건 실패, 사용자가 직접 고친 일은 `errors`에 기록한다: `{id:'er-시각', hid, at, stage, skill, cat, text, status:'열림'}`. cat은 누수·지표·데이터·구조·지시 무시·도구·환경·기타 중 하나. text에는 execute.py가 낸 실패 항목을 그대로 쓴다. 기록 전에 한 줄 알린다.
8. **승격** (오류가 개선으로 이어지게):
   - 기록한 뒤 이 하네스에서 같은 cat이면서 promo가 없는 오류가 2건 이상이면 승격을 제안한다. 한 번뿐인 일은 승격하지 않는다.
   - 우선순위: 검사 추가(그 단계의 검증 명령이나 프로젝트 테스트) > 통과 조건 수정 > 규칙 추가. 규칙 문장은 검사로 만들 수 없을 때만.
   - 사용자가 동의하면 관리실에 반영한다: 하네스 `flow[i].check`나 양식 text를 `db_write` merge로 고치고 `changes`에 `{kind, action:'수정', name, ref, parts:['승격: 범주'], synced:false}`를 남긴다. 관련 오류들은 `{promo, fix:무엇을 어떻게, promoAt:지금, status:'해결'}`로 바꾼다.
   - 같은 cat에서 promoAt 이후에 오류가 다시 나오면 "승격이 효과 없음"으로 알리고, 규칙이었다면 검사로 바꾸자고 제안한다.

## 하지 말 것
- 사이트의 `harnesses`·`mdfiles`·`stages`·`templates`·`docs`는 직접 고치지 않는다. 예외는 사용자가 동의한 승격(모드 2의 8)뿐. `skills`는 0단계의 '없는 스킬 추가'만 한다. 그 밖에 쓰는 곳은 `changes`·`errors`·`runs`뿐.
- 검사를 통과시키려고 보호 파일(status·locks·분할·eval 설정·검사 스크립트·data/raw)을 고치거나 지표를 손으로 적지 않는다.
- 계정 스킬의 SKILL.md를 통째로 다시 쓰지 않는다.
- 사이트에 없는 내용을 지어 넣지 않는다. 비어 있는 칸은 비어 있다고 말한다.
- 저장소에서는 `export.py`가 관리하는 파일(README.md, CHANGELOG.md, harnesses/, skills/, prompts/, docs/, data/ (옛 templates/·account-skills/는 지운다))만 바꾼다. 다른 파일은 건드리지 않고, force push·브랜치 삭제는 하지 않는다.