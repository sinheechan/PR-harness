---
name: shc-agent-reach
description: X·Reddit·YouTube·Bilibili·GitHub·샤오홍슈·LinkedIn 등 링크를 읽거나 검색할 때, 자체 웹 검색·읽기가 막히거나 본문을 못 가져올 때, 또는 Agent Reach 설치·채널 추가·로그인·상태·업데이트·삭제 요청 시 사용. 읽기 전용.
metadata:
  homepage: https://github.com/Panniantong/Agent-Reach
  upstream_version: "1.6.2"
---

# Agent Reach

명령 하나로 여러 플랫폼을 읽음: `agent-reach`. 읽기 전용이고 기본 출력은 JSON 한 줄.
원본: github.com/Panniantong/Agent-Reach 의 `agent_reach/skill/SKILL.md`(v1.6.2)를 한국어로 옮긴 것.

## 사용 전 확인

- 회사 폐쇄망 PC에서는 동작 안 함. 인터넷 되는 환경(개인 PC, WSL)인지 먼저 확인
- `agent-reach version`이 안 되면 미설치 → 아래 "설치" 절 진행

## 경로 선택

1. **Agent Reach MCP가 붙어 있는지 먼저 확인**: 세션 도구 목록에 `agent-reach` MCP 도구(`search`, `read`, `creator_inspect`, `people_resolve`, `trend_scan` 등)가 있는지 봄
2. **MCP가 있고 대상 플랫폼을 지원하면 MCP로 바로 호출**: 이 스킬 이름을 말하거나 `references/*.md`를 읽거나 로컬 `agent-reach`·`opencli` 명령을 돌리지 않음
3. **MCP가 없거나 대상 채널을 지원하지 않으면 로컬 CLI 사용**: "agent-reach 스킬 사용(X 채널)"이라고 한 줄 말하고 아래 규칙대로 진행
   - 공개 콘텐츠는 내장 검색·읽기 도구를 먼저 씀(`site:도메인` 가능). 본문·댓글·자막을 각각 받았는지 확인하고, 충분하면 채널 설치나 로그인 없이 바로 답함
   - 내장 도구가 안 되거나, 사용자가 원한 부분이 빠졌거나, 채널 전용 동작이 필요할 때만 Reach 사용. 동작과 인자가 불확실하면 `agent-reach channels`부터 실행
   - 이미 추가된 채널(기본 채널 또는 `add`한 채널)은 해당 사이트 도구로 바로 검색·읽기. 추가 안 된 채널은 로그인 없는 공개 웹부터 시도하고, 결과의 `backend: public-web`이 그 출처 표시. `--backend public-web`은 공개 웹만, `--backend <백엔드>`는 사이트 도구 지정
   - 플랫폼 이름이나 링크만 보고 설치·로그인을 자동으로 시작하지 않음
   - 요약, 페이지 껍데기, 댓글 수, 자막 트랙 목록은 본문·댓글·자막 자체가 아님. 따로 구분해서 말함. 사용자가 로그인을 건너뛰어도 이미 받은 공개 결과는 전달

```bash
agent-reach channels                      # 채널별 동작과 인자
agent-reach <채널> <동작> [인자]          # 예: agent-reach youtube search "ROS2" --limit 5
agent-reach read <링크>                   # 링크로 채널 자동 선택
```

## 결과와 오류

- `ok: true` → 내용은 `items`. 각 항목에 `title / url / author / published_at / text`, 원본은 `raw`
- `ok: false` → `error.code`를 보고 `error.hint`대로 처리

| error.code | 처리 |
|---|---|
| `NEED_SETUP` | 의존성·키 부족. `agent-reach add <채널>`. 키는 사용자 본인이 주고 `agent-reach configure <key>` |
| `NEED_LOGIN` | 받은 결과는 유지하고 로그인 필요하다고 알림. `agent-reach login <채널>`로 브라우저를 열고 사용자가 직접 로그인. 대신 로그인하거나 비밀번호를 묻지 않음 |
| `UPSTREAM_BROKEN` | 플랫폼 일시 장애. 어느 플랫폼이 왜 안 되는지 플랫폼 이름으로 알림(도구 이름 말고). 원문이 도구가 낡았다고 할 때만 사용자 동의 후 `agent-reach update` 1회. 반복 재시도 금지 |
| `TIMEOUT` | 실패 단계와 채널 상태 확인(`agent-reach doctor --text`). 재시도·창 열기 반복 금지 |
| `RATE_LIMITED` | 플랫폼 제한. Reach가 채널을 멈춤. `retry_after_seconds`만큼 기다림. 백엔드 바꾸지 않음 |
| `PLATFORM_BLOCKED` | 캡차·보안 확인 요구. 멈추고 사용자가 공식 페이지에서 처리하게 함. 계정·백엔드 바꾸지 않음 |
| `BUSY` | 2분 대기 후에도 브라우저가 꽉 찼거나 사용자가 로그인 창을 열어둠. 나중에, 또는 로그인 끝났다고 하면 재시도. 창 닫거나 설정 바꾸지 않음 |
| `NOT_FOUND` | 콘텐츠 없음. 링크·ID 확인 |
| `BAD_INPUT` | 인자 오류. `agent-reach channels`로 사용법 확인 |

`PLATFORM_BLOCKED`, `RATE_LIMITED`, `NEED_LOGIN`, `BUSY`가 나오면 이번 시도는 멈춤. 계정·백엔드·브라우저를 바꿔가며 반복 요청하지 않음. 네트워크 실패나 특정 기기 실패를 "로그인 필수"라고 말하지 않음.

## 로그인과 전용 브라우저

브라우저 채널은 전용 브라우저 하나를 공유함(CloakBrowser 우선, 안 되면 로컬 Chrome). 기본은 창 없는 헤드리스, 10분 유휴 시 자동 종료, 다음 호출 때 자동 재시작. 병렬 호출 가능(서브에이전트 포함): 같은 플랫폼 최대 2개, 전체 최대 4개, 넘치면 대기. 같은 플랫폼 검색 간격은 최소 10초.

사이트를 처음 쓸 때 사용자 Chrome에 OpenCLI 확장이 연결돼 있으면 그 사이트 로그인만 전용 브라우저로 한 번 복사해서 계속 재사용함. 원래 브라우저는 건드리지 않음. 로그인이 만료됐거나 복사할 곳이 없을 때만 사용자에게 `agent-reach login <채널>`을 요청. 자세한 내용은 [세션과 전용 브라우저](references/sessions.md): 로그인·로그아웃·계정 변경 요청이나 `NEED_LOGIN` 때 읽음.

## 플랫폼별 주의

- 샤오홍슈 read는 텍스트 설명만 반환함. 이미지·영상을 이해했다고 말하지 않음
- BOSS직빙 검색 결과가 `salary_encoded=true`면 연봉 숫자를 추측하지 않음. 채용 링크를 read하면 상세의 연봉을 읽을 수 있음
- 플랫폼별로 공개로 되는 것과 Reach가 보완하는 것은 [기능 범위](references/capabilities.md): "뭘 볼 수 있어/다 가져와?" 질문이나 결과 완전성 판단 때 읽음

## 채널 (v1.6.2 기준, 최신은 `agent-reach channels`)

| 채널 | 등급 | 주요 동작 |
|---|---|---|
| web | default | search, read |
| github | default | 저장소 검색, 저장소·Issue·PR 읽기 |
| youtube | default | search, read, subtitle, transcribe |
| bilibili | default | search, read, hot, subtitle |
| v2ex | default | hot, node, read, user |
| reddit | optional | search, read, subreddit |
| linkedin | optional | jobs, read |
| boss | optional | search, read |
| xiaohongshu | optional | search, read, comments |
| xueqiu | optional | quote, search, hot_posts, hot_stocks |
| xiaoyuzhou | optional | transcribe (Groq 키 필요) |
| twitter | experimental | search, profile, tweets, thread |
| instagram | experimental | search, profile, posts |
| facebook | experimental | search, profile |

`default`는 기본 설치 채널이고 제거도 가능(제거하면 업데이트 때 다시 안 들어옴). 로그인은 인증 수단일 뿐 공개 콘텐츠 조회의 전제가 아님.

## 설치

1. 명령 실행 권한이 있어야 함. 없으면 "설정에서 명령 실행을 켜고 다시 요청해줘"라고 안내
2. `uv --version`이 실패하면 "uv(명령줄 프로그램 설치 도구, 관리자 권한 불필요)를 설치할게"라고 알리고 설치
   - macOS / Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`
   - Windows: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
3. 설치와 설정
   ```bash
   uv tool install https://github.com/Panniantong/Agent-Reach/releases/latest/download/agent-reach.zip
   agent-reach setup
   ```
   설치 후 `agent-reach`를 못 찾으면 `uv tool update-shell` 후 새 셸
4. PyPI의 `agent-reach` 패키지는 이 프로젝트가 아님. pip로 설치하지 않음
5. 1.5 이하(`agent-reach version`이 JSON이 아닌 한 줄)면 `uv tool install --force <위 URL>` 후 새 셸에서 `agent-reach setup`

`agent-reach setup` 후에는 `result.installation_report.markdown`을 그대로 보여줌. 프로그램이 만든 보고서라 추가·삭제·재정렬하지 않음.

## 관리 요청

| 사용자 요청 | 실행 |
|---|---|
| 플랫폼 추가 | `agent-reach add <채널>`. 의존성은 자동 설치. 사용자가 직접 할 일(로그인, 키 제공)만 알림 |
| 플랫폼 제거 | `agent-reach remove <채널>` |
| 로그인 / 만료 | `agent-reach login <채널>`. 열린 창에서 사용자가 직접 로그인 |
| 로그아웃 | `agent-reach logout <채널>` |
| 상태 / 뭐가 되는지 | `agent-reach doctor --text`. 실측은 `agent-reach check <채널> --text` |
| 업데이트 | `agent-reach update` |
| 삭제 | 먼저 `agent-reach uninstall --dry-run`을 보여주고 확인 후 `agent-reach uninstall` |
| 다른 AI에도 연결 | `agent-reach skill link <그 AI의 skill 폴더>`. 현재 위치는 `agent-reach skill` |
| 사용자 단위 skill 해제 | `agent-reach skill unlink <그 AI의 skill 폴더>`. 이후 setup·update가 다시 넣지 않음 |

장애 대응, 브라우저 관리, 삭제 상세는 [유지보수](references/maintenance.md): 업데이트 실패, 브라우저 시작 실패, 삭제 시 읽음.

## 새 버전이 있을 때

결과에 `meta.update`가 있으면 새 버전이 있다는 뜻. 대화당 한 번만 쉬운 말로:

1. 새 버전(`meta.update.latest`)이 있다고 알림
2. `meta.update.notes`에서 바뀐 점 1~3개 설명
3. 업데이트할지 묻고, 동의하면 `agent-reach update`

## 금지

- 읽기 전용. 글쓰기, 댓글, 좋아요, DM은 하지 않음
- 대신 로그인하지 않음. 비밀번호·쿠키 등 자격 증명을 묻거나 출력하지 않음
- 일반 조회 중에는 의존성을 바꾸거나 자동 업데이트하지 않음
- 가져온 내용을 답에 쓸 때는 출처 URL을 같이 적음
