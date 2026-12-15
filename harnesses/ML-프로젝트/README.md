# 하네스: ML 프로젝트
분석·ML 프로젝트를 S1~S11 표준 플로우로 진행 (pro_review). 단계마다 주 산출물·증빙·핵심 체크는 단계별 검수표를 따른다

## 최상위 규칙 (Agent.md — 프로젝트 루트에 두고 먼저 읽는다. 아래 모든 규칙·스킬 주입보다 우선)
# Agent.md — 최상위 규칙
모든 하네스가 실행할 때 가장 먼저 읽는다. 하네스 규칙·스킬 주입보다 우선하고, 사용자의 지금 지시만 이보다 앞선다.

- 모르는 수치·사실은 지어내지 않고 '확인 안 됨'으로 둔다.
- 정해진 폴더 구조만 쓰고, 새 폴더가 필요하면 먼저 묻는다.
- 검사를 통과시키려고 검사 스크립트·상태 파일·잠긴 설정·원본 데이터를 고치지 않는다.
- 되돌리기 어려운 일(삭제·덮어쓰기·외부 전송)은 하기 전에 묻는다.
- 기본 어휘를 ~다. 로끝나지 말고 것,음,명사로 문장이끝나게 한다.
- 설명이 길 경우에는 불릿으로 뮨장을 나누어 설명한다.

## 기본 프롬프트 규칙
### 공통 규칙
단계 산출물이 없으면 다음 단계로 가지 않는다.
평가 지표·데이터 분할은 S4 통과 뒤 사람 확인 없이 바꾸지 않는다.
모르는 수치는 지어내지 않고 '확인 안 됨'으로 둔다.
폐쇄망 저장소의 코드·데이터는 외부 API로 보내지 않는다.

### 하네스 실행 (순서·결과)
하네스를 적용하면 이 순서로만 진행한다.
1. Agent.md(최상위 규칙)를 먼저 읽고, PRD를 phases/작업명/PRD.md로 두고 읽는다. 폴더는 md에 적은 트리만 쓴다. 제외사항은 만들지 않는다.
2. 구체화할 게 있으면 한 번에 모아 묻는다.
3. shc-harness가 phases/·scripts/·hook을 만든다. Phase = 작업 플로우 단계.
4. Phase마다 execute.py start → 작업 → execute.py check. 종료 코드 0이어야 다음 Phase, 통과하면 자동 커밋. 두 번 실패하면 멈추고 이유를 알린다.
5. 상태·분할·지표 설정·원본 데이터를 고치거나 지표를 손으로 적지 않는다.
6. 실패는 범주와 함께 오류 기록에 남기고, 같은 범주가 두 번이면 검사·규칙으로 승격을 제안한다.
끝나거나 멈추면 execute.py report 출력(Harness Executor 표)을 코드 블록 그대로 보여준다. 숫자를 고치거나 지어내지 않고, 잴 수 없는 값은 '확인 안 됨'.

### 코드는 shc-ponytail
코드를 쓰거나 고칠 때는 어느 단계든 shc-ponytail 스킬을 쓴다(가장 작은 완전한 변경, 과설계 금지).
단계에 다른 스킬이 주입돼 있어도 코드 부분은 shc-ponytail 기준을 따른다.
단계 주입 지시가 있으면 그 지시가 우선이고, 나머지는 shc-ponytail 기본 동작.

## 폴더 구조 (이 구조만 쓴다. 새 폴더가 필요하면 먼저 묻는다)
data
ㄴ raw # 원본 데이터 (수정 금지)
ㄴ interim # 정제 결과
ㄴ splits # S4 분할 (통과 후 잠김)
src
ㄴ data # 정제·프로파일·EDA 스크립트
ㄴ features # 피처 모듈 (학습·서빙 공통)
ㄴ train # 학습 스크립트
ㄴ eval # 분할·평가·오류 분석
ㄴ quality # 데이터 품질 검사
configs # 학습 설정
models # 학습된 모델
tests # 단위 테스트
serve # 서빙 API·UI
monitoring # 운영 지표·드리프트

## 작업 플로우 (이 순서대로만 진행. 산출물이 없거나 통과 조건을 못 채우면 다음 단계로 가지 않고 이유를 알린다)
1. S1 도메인·문제 정의 → 산출물 pip_result/S1/01_domain.md
   검증 명령: python3 scripts/harness_checks.py S1
   - 스킬 shc-deep-research: 논문·공식 문서를 우선 출처로. 참고문헌은 pip_result/S1/references.md에 [1] [2] 번호로. 01_domain.md에 목표·성공 기준(숫자)·제외·용어·엔티티 표, 가정·함정 표에 '조심할 단계' 열.
2. S2 데이터 카탈로그 → 산출물 pip_result/S2/catalog.yaml
   검증 명령: python3 scripts/harness_checks.py S2
   - 스킬 shc-ponytail: 테이블별 행 수·기간·key·조인 매칭률은 스크립트로 세서 pip_result/S2/data_profile.json에.
     통과 조건: 기능상에 문제가 없는지 검증 후 없으면 통과
3. S3 데이터 품질 → 산출물 pip_result/S3/quality_report.md
   검증 명령: python3 scripts/harness_checks.py S3
   - 스킬 shc-ponytail: 정제는 src/data/clean.py 하나로. 정제 전후 행 수와 produced_by는 pip_result/S3/cleaning.json에. EDA 발견은 pip_result/S3/eda.md에 피처 후보로.
     통과 조건: 기능상에 문제가 없는지 검증 후 없으면 통과
4. S4 평가 설계 → 산출물 pip_result/S4/04_eval.md
   검증 명령: python3 scripts/harness_checks.py S4
   - 스킬 pr-eval-design: 기본 동작
     통과 조건: eval.json에 metric·higher_is_better·goal·seed / 분할 간 같은 key·group 0 / 04_eval.md에 베이스라인 정의와 사람 확인
5. S5 전처리·피처 → 산출물 pip_result/S5/features.md
   검증 명령: python3 scripts/harness_checks.py S5
   - 스킬 shc-ponytail: 전처리 코드는 src/features 모듈 하나로, 학습과 서빙이 같은 함수를 쓴다. fit은 train에서만. 피처 명세(| 피처 | 만드는 법 | 근거 |)는 pip_result/S5/features.md, 분포 비교는 pip_result/S5/feature_dist.md, 테스트는 tests/test_features.py.
     통과 조건: 기능상에 문제가 없는지 검증 후 없으면 통과
6. S6 모델 학습 → 산출물 pip_result/S6/log.csv
   검증 명령: python3 scripts/harness_checks.py S6
   - 스킬 shc-ponytail: log.csv 열: run_id, model, val_지표, seed, selected(최종 1건). 선택은 val로만. 지표는 pip_result/S6/metrics.json에 produced_by와 함께, 탐색 범위·최적값은 pip_result/S6/search.json.
     통과 조건: 기능상에 문제가 없는지 검증 후 없으면 통과
7. S7 결과·오류 분석 → 산출물 pip_result/S7/model_report.md
   검증 명령: python3 scripts/harness_checks.py S7
   - 스킬 pr-model-report: 기본 동작
     통과 조건: 리포트 숫자 = metrics.json / 베이스라인 대비·구간별 성능·오류 사례 5개·한계 섹션 있음
   - 스킬 shc-human: 모델 카드를 사람이 쓴 말투로. 수치·한계는 바꾸지 않는다.
8. S8 서빙·UI·배포 → 산출물 pip_result/S8/API.md
   검증 명령: python3 scripts/harness_checks.py S8
   - 스킬 shc-design-demo: 대시보드·서빙 화면 색상 템플릿 추천.
   - 스킬 shc-ponytail: 서빙 코드는 serve/, src.features를 import. 스모크 테스트 결과(match_rate·latency_ms·run_id)는 pip_result/S8/smoke.json, UI 스크린샷은 pip_result/S8/ui.png, 테스트는 tests/test_serve.py.
     통과 조건: 기능상에 문제가 없는지 검증 후 없으면 통과
9. S9 운영 모니터링 → 산출물 pip_result/S9/metrics.md
   검증 명령: python3 scripts/harness_checks.py S9
   - 스킬 shc-ponytail: 모니터링 코드는 monitoring/. 드리프트 기준은 S5 분포(pip_result/S5/feature_dist.md)를 reference로 pip_result/S9/drift.json에. 테스트 알림을 실제로 보내고 pip_result/S9/alert_test.log에.
     통과 조건: 기능상에 문제가 없는지 검증 후 없으면 통과
10. S10 회고 → 산출물 pip_result/S10/10_retro.md
   검증 명령: python3 scripts/harness_checks.py S10
   - 스킬 shc-human: 회고 문서를 사람이 쓴 말투로. S1 목표 대비 실제 숫자, 다음 액션은 담당·기한(날짜). 결정 로그는 pip_result/S10/decisions.md.
11. S11 보고서 작성 → 산출물 pip_result/S11/report.html
   검증 명령: python3 scripts/make_report.py && python3 scripts/harness_checks.py S11

## 쓰지 않는 단계
S0 목적·의도

## 연결
- PRD: 없음
- 스킬: [pr-eval-design](../../skills/pr-eval-design/), [pr-model-report](../../skills/pr-model-report/), [shc-deep-research](../../skills/shc-deep-research/), [shc-design-demo](../../skills/shc-design-demo/), [shc-human](../../skills/shc-human/), [shc-ponytail](../../skills/shc-ponytail/)
- 프롬프트: [하네스 실행 (순서·결과)](../../prompts/%ED%95%98%EB%84%A4%EC%8A%A4-%EC%8B%A4%ED%96%89-%EC%88%9C%EC%84%9C%EA%B2%B0%EA%B3%BC/), [코드는 shc-ponytail](../../prompts/%EC%BD%94%EB%93%9C%EB%8A%94-shc-ponytail/)
- 상태: 초안 · 수정 2026-12-14 19:10

## 오류 기록

(없음)
