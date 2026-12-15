# 단계 라이브러리

하네스의 각 단계는 여기 값을 기본으로 쓰고, 하네스에서 바꾼 칸만 따로 저장한다.

| 단계 | 이름 | 산출물 | 검증 명령 | 스킬 |
|---|---|---|---|---|
| S1 | 도메인·문제 정의 | `pip_result/S1/01_domain.md` | `python3 scripts/harness_checks.py S1` | shc-deep-research |
| S2 | 데이터 카탈로그 | `pip_result/S2/catalog.yaml` | `python3 scripts/harness_checks.py S2` | shc-ponytail |
| S3 | 데이터 품질 | `pip_result/S3/quality_report.md` | `python3 scripts/harness_checks.py S3` | shc-ponytail |
| S4 | 평가 설계 | `pip_result/S4/04_eval.md` | `python3 scripts/harness_checks.py S4` | pr-eval-design |
| S5 | 전처리·피처 | `pip_result/S5/features.md` | `python3 scripts/harness_checks.py S5` | shc-ponytail |
| S6 | 모델 학습 | `pip_result/S6/log.csv` | `python3 scripts/harness_checks.py S6` | shc-ponytail |
| S7 | 결과·오류 분석 | `pip_result/S7/model_report.md` | `python3 scripts/harness_checks.py S7` | pr-model-report, shc-human |
| S8 | 서빙·UI·배포 | `pip_result/S8/API.md` | `python3 scripts/harness_checks.py S8` | shc-design-demo, shc-ponytail |
| S9 | 운영 모니터링 | `pip_result/S9/metrics.md` | `python3 scripts/harness_checks.py S9` | shc-ponytail |
| S10 | 회고 | `pip_result/S10/10_retro.md` | `python3 scripts/harness_checks.py S10` | shc-human |
| S11 | 보고서 작성 | `pip_result/S11/report.html` | `python3 scripts/make_report.py && python3 scripts/harness_checks.py S11` |  |
