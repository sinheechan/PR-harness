---
name: 타이타닉_생존자예측
profile: 분석 기본
status: 사용 중
desc: 표 데이터 분석·예측 프로젝트 기본형 (7단계, S1·S3·S4·S5·S6·S7·S11). 서빙이 필요하면 S8을 끼워 넣는다.
---

# 프로젝트
## 목표
승객의 생존 여부 예측

## 성공 기준
Accuracy ≥ 0.80, 베이스라인 대비 +0.05 이상

## 데이터
titanic.zip (train.csv · test.csv · gender_submission.csv) → data/raw

## 제외
- 서빙·배포·모니터링
- 대시보드 UI
- 외부 데이터 추가 수집

# 규칙
- 양식: 하네스 실행 (순서·결과)
- 양식: 코드는 shc-ponytail

## 공통 규칙
모르는 수치는 지어내지 않고 '확인 안 됨'으로 둔다.
평가 지표·분할은 S4 통과 뒤 사람 확인 없이 바꾸지 않는다.
노트북은 탐색용, 반복 실행은 src/ 스크립트로.

# 단계
## S1 도메인·문제 정의
- 스킬: shc-deep-research | 참고문헌은 pip_result/S1/references.md에 [1] [2] 번호로 2편 이상. 01_domain.md에 목표·성공 기준(숫자)·제외·용어 표.

## S3 데이터 품질
- 검증: python3 scripts/harness_checks.py S2 pip_result/S2/catalog.yaml && python3 scripts/harness_checks.py S3
- 스킬: shc-ponytail | S2도 같이 검사한다: pip_result/S2/catalog.yaml과 pip_result/S2/data_profile.json(테이블별 행 수·key). 정제는 src/data/clean.py 하나, 전후 행 수와 produced_by는 pip_result/S3/cleaning.json. EDA는 pip_result/S3/eda.md.

## S4 평가 설계

## S5 전처리·피처
- 스킬: shc-ponytail | 전처리 코드는 src/features 모듈 하나, fit은 train에서만. 피처 명세(\| 피처 \| 만드는 법 \| 근거 \|)는 pip_result/S5/features.md, 단위 테스트는 tests/test_features.py

## S6 모델 학습
- 스킬: shc-ponytail | 학습 스크립트 하나, 설정은 configs/. log.csv 열: run_id, model, val_지표, seed, selected(최종 1건). 지표는 pip_result/S6/metrics.json에 produced_by와 함께. 탐색 기록은 pip_result/S6/search.json

## S7 결과·오류 분석
- 스킬: pr-model-report
- 스킬: shc-human | 문장만 다듬고 수치·한계는 그대로

## S11 보고서 작성

# 폴더
data
ㄴ raw # 원본 데이터 (수정 금지)
ㄴ interim # 정제 결과
ㄴ splits # S4 분할 (통과 후 잠김)
src
ㄴ data # 정제·프로파일·EDA 스크립트
ㄴ features # 피처 모듈 (학습·서빙 공통)
ㄴ train # 학습 스크립트
ㄴ eval # 분할·평가·오류 분석
configs # 학습 설정
models # 학습된 모델
tests # 단위 테스트
notebooks # 탐색용 (반복 실행은 src/)
