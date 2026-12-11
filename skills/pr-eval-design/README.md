# pr-eval-design

- 상태: 수정 중
- 위치: Claude 계정 스킬 (저장 대기)
- 원본: [SKILL.md](SKILL.md)

## 설명
S4 평가 설계 — 모델을 보기 전에 지표·목표·베이스라인·분할(시간/그룹)·seed를 고정

## 통과 조건
eval.json에 metric·higher_is_better·goal·seed / 분할 간 같은 key·group 0 / 04_eval.md에 베이스라인 정의와 사람 확인

## 쓰는 하네스
- [ML 프로젝트](../../harnesses/ML-%ED%94%84%EB%A1%9C%EC%A0%9D%ED%8A%B8/) (S4)
- [타이타닉_생존자예측](../../harnesses/%ED%83%80%EC%9D%B4%ED%83%80%EB%8B%89_%EC%83%9D%EC%A1%B4%EC%9E%90%EC%98%88%EC%B8%A1/) (S4)
