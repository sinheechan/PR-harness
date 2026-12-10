# 하네스: ML 프로젝트
분석·ML 프로젝트를 S0~S10 표준 플로우로 진행 (pro_review)

## 기본 프롬프트 규칙
### 공통 규칙
단계 산출물이 없으면 다음 단계로 가지 않는다.
평가 지표·데이터 분할은 S4 통과 뒤 사람 확인 없이 바꾸지 않는다.
모르는 수치는 지어내지 않고 '확인 안 됨'으로 둔다.
폐쇄망 저장소의 코드·데이터는 외부 API로 보내지 않는다.

### 하네스 실행 순서
하네스를 적용하면 아래 순서로만 진행한다.
1. [자동] 하네스에 불러온 PRD(DOCS 문서)를 프로젝트의 docs/PRD.md로 두고 읽는다. 목표·핵심기능·제외사항을 기준으로 삼고, 제외사항은 만들지 않는다.
2. [같이] 구체화할 게 있으면 사용자에게 묻는다. 질문은 한 번에 모아서. 없으면 건너뛴다.
3. [자동] 구현 계획을 Phase로 쪼갠다. Phase는 이 하네스의 작업 플로우 단계 순서를 따른다.
4. [자동] shc-harness가 phases/{task-name}/, scripts/(execute.py·검사·보호 hook)를 만든다. 폴더 구조는 DOCS 문서 기준.
5. [자동] Phase마다 execute.py start → 작업 → execute.py check. check가 통과(종료 코드 0)해야 다음 Phase. 통과하면 자동 커밋, 두 번 실패하면 멈추고 이유를 알린다.
검증 = 폴더 + 산출물 + 단계 기본 검사(S3 스키마, S4 분할 누수·잠금, S6·S7 지표 재계산·베이스라인) + 단계별 검증 명령.
검사를 통과시키려고 상태·분할·지표 설정·원본 데이터를 고치거나 지표를 손으로 적지 않는다.
실패는 범주와 함께 오류 기록에 남기고, 같은 범주가 두 번이면 검사·규칙으로 승격을 제안한다.
사용자 일: DOCS 탭에서 PRD 쓰고 하네스에 불러오기 + 하네스 부르기 + 승격 동의.

### 하네스 실행 결과
실행이 끝나거나 멈추면 아래 형식을 코드 블록으로 보고한다. 시간은 status.json 시각으로, 테스트 수는 실제로 돌린 테스트 결과로만 쓴다. 잴 수 없으면 '확인 안 됨'.
==================================================
 Harness Executor
 Task: {task} | Phases: {전체 수} | Pending: {시작 때 대기 수}
==================================================
 ✓ Phase 1: {이름} [{초}s]
 ✗ Phase 2: {이름} [{초}s] {멈춘 이유}
 · Phase 3: {이름} [대기]
==================================================
 Task '{task}' completed!   (멈췄으면 Task '{task}' stopped at Phase N)
==================================================
총 소요 시간 {분}분 · Phase 완료 {완료}/{전체} · 테스트 통과 {n}개

### 코드는 shc-ponytail
코드를 쓰거나 고칠 때는 어느 단계든 shc-ponytail 스킬을 쓴다(가장 작은 완전한 변경, 과설계 금지).
단계에 다른 스킬이 주입돼 있어도 코드 부분은 shc-ponytail 기준을 따른다.
단계 주입 지시가 있으면 그 지시가 우선이고, 나머지는 shc-ponytail 기본 동작.

## 폴더 구조 (이 구조만 쓴다. 새 폴더가 필요하면 먼저 묻는다)
- configs/
- data/
  - raw/
  - splits/
- docs/
- experiments/
- monitoring/
- phases/
- reports/
- serve/
- src/
  - eval/
  - features/
  - quality/
  - train/

## 작업 플로우 (이 순서대로만 진행. 산출물이 없거나 통과 조건을 못 채우면 다음 단계로 가지 않고 이유를 알린다)
1. S0 목적·의도 → 산출물 docs/00_purpose.md
   검증 명령: python3 scripts/harness_checks.py S0
2. S1 도메인 분석 → 산출물 docs/01_domain.md
   검증 명령: python3 scripts/harness_checks.py S1
   - 스킬 shc-deep-research: 논문·공식 문서를 우선 출처로. 결과는 01_domain.md의 가정·함정 표에 '조심할 단계' 열을 붙여 정리.
3. S2 데이터 카탈로그 → 산출물 data/catalog.yaml
   검증 명령: python3 scripts/harness_checks.py S2
4. S3 데이터 품질 → 산출물 reports/quality_report.md
   검증 명령: python3 scripts/harness_checks.py S3
5. S4 평가 설계 → 산출물 docs/04_eval.md
   검증 명령: python3 scripts/harness_checks.py S4
6. S5 전처리·피처 → 산출물 src/features/
   검증 명령: python3 scripts/harness_checks.py S5
   - 스킬 shc-ponytail: 전처리는 src/features 모듈 하나로, 학습과 서빙이 같은 함수를 쓴다. scaler·encoder fit은 train에서만.
     통과 조건: 기능상에 문제가 없는지 검증 후 없으면 통과
7. S6 모델 학습 → 산출물 experiments/log.csv
   검증 명령: python3 scripts/harness_checks.py S6
   - 스킬 shc-ponytail: 기본 동작
     통과 조건: 기능상에 문제가 없는지 검증 후 없으면 통과
8. S7 결과·오류 분석 → 산출물 reports/model_report.md
   검증 명령: python3 scripts/harness_checks.py S7
   - 스킬 shc-visualize: 숫자는 리포트 스크립트가 낸 값만 쓴다. 베이스라인 대비와 구간별 성능을 함께 보인다.
   - 스킬 shc-human: 모델 카드를 사람이 쓴 말투로. 수치·한계는 바꾸지 않는다.
9. S8 서빙·UI·배포 → 산출물 serve/
   검증 명령: python3 scripts/harness_checks.py S8
   - 스킬 shc-design-demo: 대시보드·서빙 화면 색상 템플릿 추천.
   - 스킬 shc-ponytail: 기본 동작
     통과 조건: 기능상에 문제가 없는지 검증 후 없으면 통과
10. S9 운영 모니터링 → 산출물 monitoring/
   검증 명령: python3 scripts/harness_checks.py S9
11. S10 회고 → 산출물 docs/10_retro.md
   검증 명령: python3 scripts/harness_checks.py S10
   - 스킬 shc-human: 회고 문서를 사람이 쓴 말투로.

## 연결
- PRD: 없음
- 스킬: [shc-deep-research](../../skills/shc-deep-research/), [shc-design-demo](../../skills/shc-design-demo/), [shc-human](../../skills/shc-human/), [shc-ponytail](../../skills/shc-ponytail/), [shc-visualize](../../skills/shc-visualize/)
- 프롬프트: [하네스 실행 순서](../../prompts/%ED%95%98%EB%84%A4%EC%8A%A4-%EC%8B%A4%ED%96%89-%EC%88%9C%EC%84%9C/), [하네스 실행 결과](../../prompts/%ED%95%98%EB%84%A4%EC%8A%A4-%EC%8B%A4%ED%96%89-%EA%B2%B0%EA%B3%BC/), [코드는 shc-ponytail](../../prompts/%EC%BD%94%EB%93%9C%EB%8A%94-shc-ponytail/)
- 상태: 초안 · 수정 2026-12-10 22:58

## 오류 기록

(없음)
