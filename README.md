# PR-harness

pro_review 관리실의 하네스·스킬·프롬프트를 `/shc-harness 저장해줘`로 내보낸 저장소.
직접 고치지 말고 관리실에서 고친 뒤 다시 저장한다.

마지막 동기화: 2026-12-10 18:55

## [하네스](harnesses/)

| 이름 | 상태 | 작업 플로우 | 스킬 | 열린 오류 |
|---|---|---|---|---|
| [ML 프로젝트](harnesses/ML-%ED%94%84%EB%A1%9C%EC%A0%9D%ED%8A%B8/) | 초안 | S0 → S1 → S2 → S3 → S4 → S5 → S6 → S7 → S8 → S9 → S10 | 5 | 0 |

## [스킬](skills/)

| 이름 | 상태 | 통과 조건 | 쓰는 하네스 |
|---|---|---|---|
| [shc-deep-research](skills/shc-deep-research/) | 사용 중 | 없음 | 1 |
| [shc-design-demo](skills/shc-design-demo/) | 사용 중 | 없음 | 1 |
| [shc-harness](skills/shc-harness/) | 사용 중 | 없음 | 0 |
| [shc-human](skills/shc-human/) | 사용 중 | 없음 | 1 |
| [shc-ponytail](skills/shc-ponytail/) | 사용 중 | 있음 | 1 |
| [shc-skill-finder](skills/shc-skill-finder/) | 사용 중 | 없음 | 0 |
| [shc-visualize](skills/shc-visualize/) | 사용 중 | 없음 | 1 |
| [study-note-style](skills/study-note-style/) | 사용 중 | 없음 | 0 |

## [프롬프트](prompts/)

| 이름 | 분류 | 쓰는 하네스 |
|---|---|---|
| [코드는 shc-ponytail](prompts/%EC%BD%94%EB%93%9C%EB%8A%94-shc-ponytail/) | 코딩 | 1 |
| [하네스 실행 결과](prompts/%ED%95%98%EB%84%A4%EC%8A%A4-%EC%8B%A4%ED%96%89-%EA%B2%B0%EA%B3%BC/) | 공통 | 1 |
| [하네스 실행 순서](prompts/%ED%95%98%EB%84%A4%EC%8A%A4-%EC%8B%A4%ED%96%89-%EC%88%9C%EC%84%9C/) | 공통 | 1 |

## [DOCS](docs/)

| 이름 | 목표 | 불러온 하네스 |
|---|---|---|
| (없음) | | |

## 폴더

- `harnesses/이름/` README.md 주입 문구·오류 기록, harness.json
- `skills/이름/` README.md 설명·통과 조건, SKILL.md 계정 원본
- `prompts/이름/` README.md 규칙 내용
- `docs/이름/` README.md PRD(목표·핵심기능·제외사항)
- `data/export.json` 관리실 전체 백업, `CHANGELOG.md` 동기화 이력
