# edu-bridge-web

아동·보호자 듀얼 플랫폼 MVP의 프론트엔드 뼈대입니다. 순수 HTML/CSS/JS + PWA 구성이며 GitHub Pages로 바로 배포할 수 있습니다.

## 폴더 구조

```
edu-bridge-web/
├─ index.html          # 시작 페이지: [아동용 시작하기] / [보호자용 시작하기]
├─ manifest.json       # PWA 매니페스트
├─ sw.js               # 최소 런타임 캐싱 서비스 워커
├─ auth/               # 사전 작업(로그인·가입·연동) 페이지
│  ├─ parent-login.html    # 보호자 로그인 (mock, 비밀번호 보기 토글, 데모로 둘러보기)
│  ├─ parent-signup.html   # 보호자 가입 + 아동 아이디 등록·연동 (학년·동의 필수)
│  ├─ child-login.html     # 아동 입장 (등록 아이디 또는 데모 아이디, 소리로 듣기)
│  └─ child-signup.html    # 아이용 아이디 만들기 안내 (보호자가 만들어 준다는 쉬운 말)
├─ shared/             # 공통 CSS(E안 토큰·부품)·설정·이벤트 버스·세션 헬퍼(session.js)·e-auth.js
├─ child/              # 아동용 (games/sample-game 템플릿 1개)
│  └─ play/            # 놀이 5개 목록 + 진행 n/5 + 게임 화면 자리 (.play-* 접두어)
├─ parent/             # 보호자용 (feed / care 물리적 분리)
│  ├─ _shared/         # 공통 상단(기관띠+헤더)·footer·모바일 탭바, 데이터 규격 주석
│  ├─ feed/            # ★ 서비스 메인 페이지 — 숏폼 배너·연동 자녀·홈카드 (.feed-* 접두어)
│  ├─ map/             # 우리 동네 교육기관 — 카카오맵 + 목록·필터·내 주변·구별 보기 (.map-* 접두어)
│  ├─ support/         # 30초 체크 + 지원 제도 목록 + 저장함 (.sup-* 접두어)
│  ├─ faq/             # 자주 묻는 질문 아코디언 (.faq-* 접두어)
│  └─ care/            # 코칭·리포트·기관 연계 (.care-* 접두어)
└─ admin/              # 시연용 대시보드 껍데기
```

## 페이지 이동 흐름

```
index.html (시작)
 ├─ [보호자용으로 시작] → auth/parent-login.html ──(로그인 / 데모로 둘러보기)──→ parent/feed/index.html (메인)
 │     └─ 처음이면 auth/parent-signup.html ──(가입·연동 완료)──────────────────↗   ├─ 홈카드 → parent/map, parent/support, parent/care
 │                                                                                 ├─ 상단 메뉴: 지도 / 지원 / 자주 묻는 질문 (모바일은 하단 탭바)
 │                                                                                 └─ 헤더: 저장함 · "○○ 보호자님" · 로그아웃
 └─ [아이용으로 시작]   → auth/child-login.html  ──(입장)──────────────────────→ child/play/index.html
                          ├─ 데모 아이디로 간편 입장 가능
                          └─ 아이디가 없으면 auth/child-signup.html (안내 화면)

(개발용, 시작 페이지 하단) 메인 피드 바로 열기 · 관리자 대시보드
```

- 보호자·아이 화면 모두 E안 토큰(`--e-*`)과 부품(`.e-*`)을 `shared/common.css`에서 1번만 정의해 재사용합니다. 보호자 상단·하단은 `parent/_shared/parent-nav.js`가 주입합니다.
- **서비스 메인 페이지**는 `parent/feed/index.html` 입니다. 가입·연동을 마치면 이곳으로 이동합니다.
- `parent/index.html`은 `./feed/index.html`로 보내는 단순 이동 페이지입니다. (로그인 검사 아님)

## VS Code Show Preview 로 직접 디버깅

`parent/feed/index.html`, `parent/care/index.html`, `child/index.html` 등 **각 화면을 직접 열어도 시작·가입 페이지로 강제 이동하지 않습니다.**

- 저장된 연동 세션(`localStorage`)이 없으면 `shared/session.js`가 **데모 세션**(테스트 보호자 + 아동 `demo-child`)을 대신 사용하므로 `mock.json`이 바로 렌더링됩니다.
- 보호자 화면 상단 헤더에는 `○○ 보호자님`(데모) 또는 가입한 닉네임이 표시됩니다. 아이 화면은 기존 상태 바에 아동 아이디(또는 `데모 모드`)가 표시됩니다.
- 저장된 세션을 지우려면 브라우저 콘솔에서 `EduSession.reset()` 을 실행하세요. (헤더의 로그아웃 버튼도 같은 함수를 호출합니다. 저장함도 함께 지워집니다.)
- 일부 Show Preview 환경에서는 `localStorage`가 유지되지 않을 수 있으며, 이 경우에도 데모 세션으로 동작합니다.
- 서비스 워커(`sw.js`)는 Show Preview 환경에서는 등록되지 않거나 무시될 수 있습니다. (동작에는 영향 없음)

## 세션·가입 (mock)

- `USE_MOCK=true`: 가입·연동 정보를 `localStorage`(`edu:session`)에 저장합니다. 비밀번호·토큰은 저장하지 않습니다.
- 가입 필수 5개: 보호자 닉네임, 거주 지역(시·군·구), 아동 아이디, 학년(초1~초6 → `childGrade`), 법정대리인 동의(`consentSigned`, `consentSignedAt`). 주민번호·생년월일은 받지 않습니다.
- 선택 `supportTags`(무료 교육·돌봄 지원 추천용)는 **원문을 저장하지 않고** `hasSupportFilter`(boolean)만 저장합니다. `USE_MOCK=false`에서는 HTTPS로 `POST /api/v1/auth/parent-signup`(FastAPI)에 보내고, 서버가 암호화해 Supabase에 보관합니다. (`parent-signup.html`의 TODO 참고)
- 저장함(`edu:saved`)에는 기관·지원 제도의 id 문자열만 보관합니다.
- 아동 아이디 규칙: 영문 소문자·숫자·하이픈(`-`) 3~20자. `demo-child`는 데모용 예약 아이디입니다.
- `USE_MOCK=false`일 때의 실제 API 호출 위치는 각 페이지/`session.js`의 `TODO`로 표시했습니다.

## 로컬 실행

서비스 워커와 `fetch(mock.json)`은 `file://`에서 동작하지 않으므로 간단한 정적 서버를 사용하세요.

```bash
cd edu-bridge-web
python -m http.server 5500
# http://localhost:5500/
```

**지도 화면(`parent/map/`): 로컬은 3000 또는 5500 포트, 배포는 GitHub Pages 주소로 여세요.** 카카오 JavaScript SDK 도메인에 등록된 주소에서만 지도가 뜹니다. 등록되지 않은 포트나 주소로 열면 SDK 로딩이 실패해 목록 전용 모드가 됩니다.

- **로컬 3000:** 저장소 루트(`edu-bridge-web/`의 한 단계 위)에서 `python -m http.server 3000` → `http://127.0.0.1:3000/edu-bridge-web/parent/map/index.html`
- **로컬 5500:** `edu-bridge-web/`에서 `python -m http.server 5500` → `http://127.0.0.1:5500/parent/map/index.html`
- **VS Code Live Server:** 포트를 3000 또는 5500으로 설정해 열기 (서빙 루트에 따라 주소의 `/edu-bridge-web` 앞부분이 달라집니다.)
- **배포:** GitHub Pages 주소(`https://<user>.github.io/<repo>/parent/map/index.html`)로 엽니다. 이 주소의 출처(`https://<user>.github.io`)가 카카오 JavaScript SDK 도메인에 등록되어 있어야 합니다.

지도 핀이 안 뜨면 주소 끝에 `?debug=1`을 붙여 진단 패널로 원인을 확인하세요. (키 값과 좌표는 표시하지 않습니다.)

## 우리 동네 교육기관 지도 (`parent/map/`)

### 1) 카카오맵 설정 (JavaScript 키만 사용, 개발·배포 공용)

REST 키는 쓰지 않습니다. 좌표·주소 검색은 브라우저에서 카카오맵 JavaScript SDK(`libraries=services,clusterer`)로 **페이지가 열릴 때 실시간으로만** 하고, 결과는 메모리에만 두며 localStorage·sessionStorage·파일에 저장하지 않습니다.

1. [카카오 개발자 콘솔](https://developers.kakao.com)에서 앱을 만들고 **카카오맵 사용 설정을 ON**으로 바꿉니다.
2. **JavaScript SDK 도메인**에 아래 주소를 등록합니다. (플랫폼 > Web)
   - `http://127.0.0.1:3000`
   - `http://localhost:3000`
   - `http://127.0.0.1:5500`
   - `http://localhost:5500`
   - 배포 주소: `https://<user>.github.io` (GitHub Pages 출처)
3. **개발·배포 공용 JS 키 포함(카카오 등록 도메인에서만 동작).** `parent/map/kakao-config.js`에 JavaScript 키가 들어 있고 저장소에 함께 커밋됩니다. `kakao-config.example.js`는 키가 빈 예시 파일입니다. JavaScript 키는 브라우저에 노출되는 값이라, 등록한 도메인이 아닌 곳에서는 동작하지 않는 것으로 보호합니다. 따라서 **카카오 개발자 콘솔의 도메인 등록을 반드시 유지**하고, REST 키·Admin 키 같은 비공개 키는 이 파일에 넣지 마세요.
4. 키 파일이 없거나 SDK 로딩에 실패하면 지도 없이 **목록 전용 모드**로 동작합니다. (목록·필터·상세 안내는 그대로 사용 가능)

실행 방법과 지도 화면 주소는 위의 "로컬 실행"을 따르세요. 내 위치(geolocation)는 `localhost`/`127.0.0.1`에서는 동작하지만, **배포할 때는 HTTPS가 필요**합니다. GitHub Pages는 HTTPS이므로 위치 기능도 그대로 동작합니다.

### 2) 기관 데이터 만들기 (한 번만 실행)

엑셀 `기관모음클로드조사_사진반영.xlsx`(와 선택 CSV)를 `data/raw/`에 두고 실행합니다. `data/raw/`는 공개 배포에서 제외되고, 생성된 `data/*.json`만 커밋합니다.

```bash
cd edu-bridge-web
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r scripts/requirements.txt
python scripts/build-institutions.py
```

- 결과: `data/institutions.json`, `data/districts.json`, `data/filter-options.json`. 좌표는 비어 있고(`lat`/`lng` null), 공공데이터 CSV에 위도·경도가 있을 때만 채웁니다.
- 각 장소에는 지도가 실시간 검색에 쓰는 `geocodeQuery`(주소)와 `keywordQuery`(괄호 안 장소명)가 들어 있습니다. 같은 주소(`locationKey`)는 마커 하나로 합쳐 상세카드에 여러 서비스를 함께 보여 줍니다.
- `scope`: `point`(지도 마커) · `citywide`("서울 어디서나 이용" 카드) · `district`(구 정보 패널에만 표시, 마커 없음).
- 지도 화면은 `../../data/institutions.json`을 읽고, 읽지 못하면 `parent/map/mock.json`의 `[예시]`로 대체합니다.
- 원문의 "확인 필요"는 그대로 보여 줍니다. 화면 표시용 문구 순화(`MapLabels.soften`)는 화면에서만 적용되고 JSON 원문은 바꾸지 않습니다.

## 지원 제도 실데이터 (`parent/support/`)

1. `edu-bridge-web/.env`에 `DATA_GO_KR_KEY=`(공공데이터포털 **Decoding** 키)를 넣습니다. `.env`는 커밋되지 않고, 키는 출력하지 않습니다. (`.env.example` 참고)
2. `python scripts/build-supports.py --probe`로 응답 필드명과 건수를 먼저 확인합니다. (중앙부처는 하루 100회 한도라 상세조회를 `data/raw/supports-cache.json`에 캐시합니다.)
3. `python scripts/build-supports.py`로 `data/supports.json`을 만들어 커밋합니다. 읽지 못하면 화면은 `parent/support/mock.json`의 `[예시]`로 대체합니다.

## 규칙

- 모든 링크·경로는 `./` 또는 `../` 상대 경로만 사용합니다. (`/`로 시작하는 절대 경로 금지)
- 폴더·파일명은 소문자와 하이픈(`-`)만 사용합니다. (`README.md` 제외, `parent/_shared`는 예외)
- API 키·비밀번호는 코드에 넣지 않습니다. 이 저장소에는 공개 가능한 값만 둡니다.
- `parent/feed/`와 `parent/care/`는 서로 파일을 import하지 않습니다. 공통 규격은 `parent/_shared/`에서만 공유합니다.
- CSS 클래스 접두어: `e-*`(E안 공통 부품, `shared/common.css`·`parent-shell.css`), `feed-*`(feed), `care-*`(care), `map-*`(지도), `sup-*`(지원 제도), `faq-*`(FAQ), `play-*`(아이 놀이), `su-*`(보호자 가입 폼), `st-*`(시작 페이지), `session-bar-*`(아이 화면 상태 바).
- 비낙인 원칙: 진단·점수·%·등급·"경계선 지능/위험/저소득" 같은 표현을 화면에 쓰지 않습니다.
- 기관·제도·FAQ·놀이 이름과 서비스명·로고·수집 시각은 `[ ]`·`[예시]` 자리 표시입니다. 실제 값으로 교체하기 전까지 지어내지 않습니다.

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
- 지도(`parent/map`)는 카카오 JavaScript 키(`kakao-config.js`)가 있고, 현재 주소가 카카오에 등록된 도메인일 때만 표시됩니다. 그렇지 않으면 목록 전용 모드입니다. 길찾기는 카카오맵 링크로 새 창을 엽니다.
- 좌표는 저장하지 않고 열 때마다 실시간으로 찾으므로, 목록이 먼저 나오고 위치는 잠시 뒤 채워집니다. 못 찾은 장소는 "지도 위치 확인 중"으로 목록에만 표시됩니다.
- 푸터의 개인정보처리방침·아동 개인정보 보호 정책·이용약관·데이터 출처 링크는 문서가 없어 `#` 자리 링크입니다.
- 아이 놀이 화면의 게임 영역은 `[추후 구현]` 자리이고, 진행 n/5는 화면 안에서만 세며 저장하지 않습니다.
- 현재 가입·로그인은 mock(브라우저 저장)이며 실제 인증이 아닙니다. 아동 아이디는 보안 수단이 아닙니다.
- 관리자 화면에는 인증이 없습니다. 실서비스 전에 반드시 서버 측 인증을 붙이세요.
