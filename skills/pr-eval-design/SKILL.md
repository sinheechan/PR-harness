---
name: "pr-eval-design"
description: "하네스 S4 평가 설계 단계에서 모델을 보기 전에 지표·목표·베이스라인·분할(시간/그룹)·seed를 고정할 때 사용. pro_review 데이터 분석 하네스 전용."
---

# pr-eval-design — 채점 기준을 먼저 잠근다

모델을 만들기 전에 "무엇으로, 어떤 데이터로, 무엇과 비교해" 평가할지 정하고 파일로 고정한다. S4를 통과하면 execute.py가 분할·eval 설정을 잠그므로, 이후에는 사람 확인 없이 바꿀 수 없다. 결과 파일은 `pip_result/S4/`에 두고, 분할 데이터(csv)만 `data/splits/`에 둔다.

## 순서
1. docs/PRD.md와 S1 문제정의서 pip_result/S1/01_domain.md의 성공 기준을 읽는다. 지표 이름은 문제정의서에 적힌 것과 같게 쓴다(검사가 대조한다). 지표가 정해져 있지 않으면 지표 후보 2~3개와 장단점을 보여주고 사용자에게 고르게 한다.
2. 분할 방식을 정한다.
   - 같은 대상(승객·항적·사용자·영상)의 행이 여러 개면 **그룹 분할**. 그룹 키를 split.json의 group에 적는다.
   - 시간 순서가 의미 있으면 **시간 분할**(과거로 학습, 미래로 평가).
   - 둘 다 아니면 층화 무작위 분할. seed 고정.
3. 베이스라인을 정한다: 분류는 다수 클래스(또는 단순 규칙), 회귀는 평균/중앙값. 계산 방법을 04_eval.md에 적는다.
4. 아래 파일을 만든다. 분할 파일은 스크립트(src/eval/make_splits.py)로 만들고 손으로 편집하지 않는다.
5. 04_eval.md 맨 아래에 "사람 확인: (날짜, 확인자)" 줄을 두고, 사용자에게 확인을 받은 뒤 채운다.

## 만드는 파일
- pip_result/S4/eval.json: {"metric": "accuracy", "higher_is_better": true, "goal": 0.80, "seed": 42}
- pip_result/S4/split.json: {"files": {"train": "data/splits/train.csv", "test": "data/splits/test.csv"}, "key": "PassengerId", "group": "(그룹 분할일 때만)"}
- data/splits/train.csv, test.csv (필요하면 valid.csv)
- pip_result/S4/04_eval.md: 지표와 이유, 목표값, 베이스라인 정의, 분할 방식과 이유, 누수 위험과 대응, 사람 확인
  - 분할 결과표: | 분할 | 기간 | 건수 | 클래스 분포 |. 건수는 분할 파일의 실제 행 수(검사가 대조한다)

## 하지 말 것
- 테스트셋을 보거나 테스트셋으로 지표·임계값을 고르지 않는다.
- 모델을 먼저 돌리지 않는다. S4 검사 시점에 pip_result/S6/metrics.json이나 실험 로그가 있으면 실패한다.
- 전처리 통계(평균·스케일러 등)를 분할 전에 계산하지 않는다.
- 목표값을 결과를 보고 바꾸지 않는다.

## 통과 조건
- eval.json에 metric·higher_is_better·goal·seed가 있다.
- 분할 사이에 같은 key(그룹 분할이면 group) 값이 0개다.
- 04_eval.md에 베이스라인 정의, 분할 이유, 분할 결과표, 사람 확인 줄이 있다.
- 평가 지표가 pip_result/S1/01_domain.md에도 적혀 있다.
- 검증: `python3 scripts/harness_checks.py S4` 와 execute.py 기본 검사(분할 누수·잠금) 통과.