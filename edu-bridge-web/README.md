# edu-bridge-web

아동·보호자 듀얼 플랫폼 MVP의 프론트엔드 뼈대입니다. 순수 HTML/CSS/JS + PWA 구성이며 GitHub Pages로 바로 배포할 수 있습니다.

## 폴더 구조

```
edu-bridge-web/
├─ index.html          # 시작 페이지: [아동용 시작하기] / [보호자용 시작하기]
├─ manifest.json       # PWA 매니페스트
├─ sw.js               # 최소 런타임 캐싱 서비스 워커
├─ auth/               # 사전 작업(가입·연동) 페이지
│  ├─ parent-signup.html   # 보호자 가입 + 아동 아이디 등록·연동
│  └─ child-login.html     # 아동 입장 (등록 아이디 또는 데모 아이디)
├─ shared/             # 공통 CSS·설정·이벤트 버스·세션 헬퍼(session.js)
├─ child/              # 아동용 (games/sample-game 템플릿 1개)
├─ parent/             # 보호자용 (feed / care 물리적 분리)
│  ├─ _shared/         # 공통 상태 바·하단 탭, 데이터 규격 주석
│  ├─ feed/            # ★ 서비스 메인 페이지 — 숏폼 피드 (.feed-* 접두어)
│  └─ care/            # 코칭·리포트·기관 연계 (.care-* 접두어)
└─ admin/              # 시연용 대시보드 껍데기
```

## 페이지 이동 흐름

```
index.html (시작)
 ├─ [보호자용 시작하기] → auth/parent-signup.html ──(가입·연동 완료)──→ parent/feed/index.html (메인)
 │                                                                       ├─ 하단 탭 ↔ parent/care/index.html
 │                                                                       └─ 상단 바: 가입·연동 / 시작 페이지
 └─ [아동용 시작하기]   → auth/child-login.html  ──(입장)──────────────→ child/index.html
                          └─ 데모 아이디로 간편 입장 가능

(개발용, 시작 페이지 하단) 메인 피드 바로 열기 · 관리자 대시보드
```

- **서비스 메인 페이지**는 `parent/feed/index.html` 입니다. 가입·연동을 마치면 이곳으로 이동합니다.
- `parent/index.html`은 `./feed/index.html`로 보내는 단순 이동 페이지입니다. (로그인 검사 아님)

## VS Code Show Preview 로 직접 디버깅

`parent/feed/index.html`, `parent/care/index.html`, `child/index.html` 등 **각 화면을 직접 열어도 시작·가입 페이지로 강제 이동하지 않습니다.**

- 저장된 연동 세션(`localStorage`)이 없으면 `shared/session.js`가 **데모 세션**(테스트 보호자 + 아동 `demo-child`)을 대신 사용하므로 `mock.json`이 바로 렌더링됩니다.
- 각 화면 상단의 상태 바에 현재 연동 아동 아이디(또는 `데모 모드`)가 표시되고, 가입·연동/시작 페이지로 돌아가는 링크가 있습니다.
- 저장된 세션을 지우려면 브라우저 콘솔에서 `EduSession.reset()` 을 실행하세요.
- 일부 Show Preview 환경에서는 `localStorage`가 유지되지 않을 수 있으며, 이 경우에도 데모 세션으로 동작합니다.
- 서비스 워커(`sw.js`)는 Show Preview 환경에서는 등록되지 않거나 무시될 수 있습니다. (동작에는 영향 없음)

## 세션·가입 (mock)

- `USE_MOCK=true`: 가입·연동 정보를 `localStorage`(`edu:session`)에 저장합니다. 비밀번호·토큰은 저장하지 않습니다.
- 아동 아이디 규칙: 영문 소문자·숫자·하이픈(`-`) 3~20자. `demo-child`는 데모용 예약 아이디입니다.
- `USE_MOCK=false`일 때의 실제 API 호출 위치는 각 페이지/`session.js`의 `TODO`로 표시했습니다.

## 로컬 실행

서비스 워커와 `fetch(mock.json)`은 `file://`에서 동작하지 않으므로 간단한 정적 서버를 사용하세요.

```bash
cd edu-bridge-web
python -m http.server 5500
# http://localhost:5500/
```

## 규칙

- 모든 링크·경로는 `./` 또는 `../` 상대 경로만 사용합니다. (`/`로 시작하는 절대 경로 금지)
- 폴더·파일명은 소문자와 하이픈(`-`)만 사용합니다. (`README.md` 제외, `parent/_shared`는 예외)
- API 키·비밀번호는 코드에 넣지 않습니다. 이 저장소에는 공개 가능한 값만 둡니다.
- `parent/feed/`와 `parent/care/`는 서로 파일을 import하지 않습니다. 공통 규격은 `parent/_shared/`에서만 공유합니다.
- CSS 클래스 접두어: `feed-*`(feed), `care-*`(care), `parent-nav-*`(공통 탭), `session-bar-*`(공통 상태 바), `start-*`(시작 페이지).

## 설정 (`shared/config.js`)

| 키 | 설명 |
| --- | --- |
| `API_BASE_URL` | 백엔드(`edu-bridge-api`) 주소 |
| `USE_MOCK` | `true`면 각 영역의 `mock.json` 사용 |

## 배포 (GitHub Pages)

- `edu-bridge-web/` 폴더 내용이 사이트 루트가 되도록 배포합니다. (예: 이 폴더를 별도 저장소로 두거나 GitHub Actions로 이 폴더를 배포)
- `parent/_shared/`처럼 `_`로 시작하는 폴더가 Jekyll에 무시되지 않도록 `.nojekyll` 파일을 유지하세요.
- 저장소 하위 경로(`https://<user>.github.io/<repo>/`)에서도 동작하도록 상대 경로만 사용했습니다.

## 알려진 제한

- PWA 아이콘은 파일 수 최소화를 위해 아직 포함하지 않았습니다. 추후 `manifest.json`에 추가하세요.
- 현재 가입·로그인은 mock(브라우저 저장)이며 실제 인증이 아닙니다. 아동 아이디는 보안 수단이 아닙니다.
- 관리자 화면에는 인증이 없습니다. 실서비스 전에 반드시 서버 측 인증을 붙이세요.
