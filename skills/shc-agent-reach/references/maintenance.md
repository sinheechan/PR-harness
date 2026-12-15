# 유지보수

업데이트 실패, 브라우저 시작 실패, 채널 오류, 삭제 요청 때 읽음.

- 업데이트: `agent-reach update`는 Agent Reach, 추가된 채널 도구, skill을 업그레이드. `agent-reach update --check`는 새 버전 여부만 확인. 사용자 동의 후에만 실행
- 상태: `agent-reach doctor --text`는 로컬 상태만 읽고 네트워크 안 씀. `agent-reach check <채널> --text`는 네트워크로 1회 실측(`--search`는 검색·채용만). 설치 성공이 실측 통과는 아님
- 브라우저: `agent-reach browser status` 상태, `browser setup` 커널·확장 준비, `browser stop` 종료. CloakBrowser 다운로드 실패 후 네트워크를 고치면 `browser setup --retry-cloak`
- 실패 단계 구분: 의존성 다운로드, 브라우저 연결, 로그인, 페이지 로드, 플랫폼 제한은 각각 다름. 네트워크 타임아웃을 로그인 만료라고 하지 않음
- 상위 도구 오류: 오류와 버전을 기록하고 사용자 동의 후 `agent-reach update` 1회. 상위 도구 설치 파일 수정 금지, 반복 재시도 금지
- `PLATFORM_BLOCKED`, `RATE_LIMITED`, `NEED_LOGIN`, `BUSY`는 이번 시도를 멈추고 사용자 처리 후 계속. 창 반복 열기 금지
- 키와 프록시: `agent-reach configure groq-key | openai-key | proxy | github-token`. 값은 사용자 본인이 제공
- 포트 충돌(`Port <n> belongs to an unmanaged browser`): 다른 프로그램이 전용 브라우저 포트(기본 9222)를 씀. 그 프로그램을 끄지 말고 사용자 동의 후 `agent-reach configure browser-port <빈 포트>`
- 삭제: 먼저 `agent-reach uninstall --dry-run`으로 범위를 보여주고 확인 후 `agent-reach uninstall`. Reach가 설치한 것만 지우고 사용자의 다른 파일과 브라우저는 유지
- 업데이트 실패나 롤백은 저장소의 `docs/troubleshooting.md` 참고
