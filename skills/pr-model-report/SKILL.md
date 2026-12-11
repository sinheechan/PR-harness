---
name: "pr-model-report"
description: "하네스 S7 결과·오류 분석 단계에서 베이스라인 대비·구간별 성능·오류 사례·한계를 리포트(모델 카드)로 정리할 때 사용. 숫자는 metrics.json 그대로."
---

# pr-model-report — 믿을 수 있는 결과 리포트

숫자는 스크립트가 만들고, 리포트는 그 숫자를 옮기고 해석만 한다. 손으로 쓴 숫자는 검사에서 실패한다. 결과 파일은 모두 `pip_result/S7/`에 둔다(지표 파일만 `pip_result/S6/metrics.json`).

## 순서
1. src/eval/evaluate.py(없으면 만든다)가 저장된 모델로 테스트셋을 평가해 pip_result/S6/metrics.json을 쓴다:
   {"metric": "accuracy", "model": 0.83, "baseline": 0.62, "produced_by": "python3 src/eval/evaluate.py", "segments": {"성별=여": 0.91, "성별=남": 0.78}}
2. 같은 스크립트가 오분류 상위 N개를 pip_result/S7/errors.csv로 쓴다(id·예측·정답·주요 피처). 그다음 사례마다 '원인' 열에 원인 태그(예: 결측 대체, 경계값, 라벨 의심, 드문 구간)를 채운다. 원인이 빈 행이 있으면 검사에서 실패한다.
3. pip_result/S7/model_report.md를 아래 목차로 쓴다. 숫자는 metrics.json 값을 그대로 옮긴다(소수 자릿수만 맞춤).
4. 목표 미달이면 숨기지 않고 첫 줄에 적는다. 다음에 해볼 것 2~3개를 근거와 함께.

## model_report.md 목차
1. 결론 한 줄 (지표·값·목표 달성 여부)
2. 베이스라인 대비
3. 구간별 성능 (segments)
4. 오류 사례 (상위 5개와 공통 패턴)
5. 선행 논문과 비교 (pip_result/S1/references.md 번호로 인용, 데이터·조건이 다르면 그 차이를 함께)
6. 한계 · 쓰면 안 되는 상황
7. 재현 방법 (명령 한 줄, 데이터 해시, seed)

## 하지 말 것
- metrics.json에 없는 숫자를 만들지 않는다. 계산이 필요하면 스크립트에 추가해서 다시 돌린다.
- 테스트셋을 보고 모델을 다시 고르지 않는다(그러려면 S6로 돌아가고 오류 기록에 남긴다).

## 통과 조건
- 리포트의 모델 지표 값이 metrics.json의 model 값과 같다.
- 베이스라인 대비·구간별 성능·오류 사례·논문 비교·한계 섹션이 있다.
- pip_result/S7/errors.csv의 모든 행에 원인 태그가 있다.
- 검증: `python3 scripts/harness_checks.py S7` 와 execute.py 기본 검사(지표 재계산 일치·베이스라인보다 나음) 통과.