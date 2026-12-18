# edu-bridge-merged (14 + 15 + 16 + step03 통합)

`edu-bridge-api`(14번 한 판 수신), `step15_guardian_signup`(15번 가입), `16_supabase`(16번 저장·점수 암호화),
`step03`(앞단 분석·수집)을 한 프로젝트로 합쳤습니다. 원래 폴더는 그대로 두었습니다.

## 한 번에 보는 흐름

```
[게임] → web03/collector.mjs ─ web03/sender.mjs ─→ POST /api/v1/sessions ─→ 검증 → app/quality.py(보류 판정)
                                                                       → analysis03 (step03 06·07번 분석) → SQLite 저장
[보호자 화면] ───────────────────────────────→ POST /api/v1/guardian/signup → guardian_signup(15번) → 연결·프로필·점수(16번 암호화)
```

| 폴더 | 출처 | 역할 |
|---|---|---|
| `app/` | edu-bridge-api | FastAPI 서버. 한 판 수신, 가입 연결, SQLite 개발 저장소 |
| `analysis03/` | step03 | 06 `session_reader`(읽기·검사), 07 `quality07`(품질·진행), `adapter.py`(서버 연결) |
| `guardian_signup/` | step15 | 가입 6항목 검증·흐름 (저장소만 `app/guardian.py`에서 교체) |
| `edu_api16/`, `sql/` | 16_supabase | 점수 AES-256-GCM 암호화, Supabase(Postgres) 스키마·RLS |
| `web03/` | step03 | 수집기 `collector.mjs` + 서버 응답 연결 `sender.mjs`(신규) |
| `analyzer_samples/` | 공용 | 익명 예시(자동 로봇 로그) |
| `tests/` | 전부 | `test_sessions.py`(14), `guardian/`(15), `supabase16/`(16), `analysis03/`(step03), `test_integration.py`(통합) |

## 바뀐 것

- **step03 반영**: 서버의 분석 연결 자리(`ANALYSIS_ENTRYPOINT`) 기본값을 `analysis03.adapter:analyze_session`으로 했습니다. 분석 가능한 판은 step03의 읽기·품질 판정 결과가 DB `analysis_json`에 저장되고, 응답에는 상태(`analysis.pipeline: "ok"`)만 나갑니다. 끄려면 `ANALYSIS_ENTRYPOINT=off`.
- **step03 코드**: 파일 간 `import`를 패키지 방식(`from .session_reader ...`)으로 바꿨습니다. 로직은 그대로입니다.
- **수집기↔서버 응답 불일치 수정**: `collector.mjs`는 `{stored:true, session_id}`를 기대하지만 서버는 `storage.stored`로 줍니다. `web03/sender.mjs`가 변환합니다 (저장 완료만 '확인', 202 시험저장·5xx는 대기열 유지, 400/401/403/409/422는 '막힘').
- **가입(15) 연결**: `POST /api/v1/guardian/signup`(잠정 주소). 인증은 게임 전송과 같은 방식, 자녀 연결은 같은 DB `child_links`를 씁니다. 그래서 가입한 보호자·자녀·학년으로 곧바로 한 판 전송이 됩니다. 자녀 ID는 한 보호자만 가질 수 있고, 다른 학년으로 재가입해도 원본 학년은 유지(충돌 표시만).
- **점수(16) 연결**: 산식(24번)이 없으면 점수를 만들지 않고 `pending_rule`로만 기록합니다. 산식이 점수를 내면 AES-256-GCM 암호문으로만 저장하고, 키가 없으면 가입 전체를 취소합니다(연결·프로필·점수 한 트랜잭션). `supportTags` 원본은 저장하지 않습니다.
- 서버 버전 `0.16.0`, `child_links`에 `grade_conflict` 칸 추가(기존 14번 DB 파일은 시작할 때 자동 보강).

## Windows PowerShell 실행

```powershell
cd "C:\Users\joomi\OneDrive\바탕 화면\파밍톤\edu-bridge-merged"
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # 막히면: Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
pip install -r requirements-dev.txt
.\scripts\run_all_checks.ps1           # Python + Node 시험
```

서버 (개발용 모의 인증):

```powershell
$env:APP_ENV = "dev"; $env:AUTH_MODE = "dev"; $env:SEED_DEV_DATA = "1"
python -m uvicorn app.asgi:app --host 127.0.0.1 --port 8000
```

다른 창에서: `python scripts\smoke_requests.py http://127.0.0.1:8000 analyzer_samples` (예상: `합계 18건 중 통과 18, 실패 0`), 문서는 `http://127.0.0.1:8000/docs` (인증 칸에 `dev:내아이디`).

## 설정값 (`.env.example`)

기존 14번 설정 + `EDU_SCORE_KEYS`/`EDU_SCORE_ACTIVE_KEY`(산식이 점수를 낼 때만 필요). 값은 코드·저장소·채팅에 넣지 않고 환경변수/`.env`에만 둡니다.

## 17번 (가입 → 수집 → 서버 → DB → 통계 연결)

결과·실행 방법·남은 문제는 `README_17.md`를 보세요. 실제 게임 기록 12판은 `dev_records17/`, 시험은 `tests/test_step17.py`입니다.

## 확인한 것 / 못 한 것

확인: Python 시험 151개 통과(65개는 DB 시험·선택 시험으로 건너뜀), Node 시험 10개 통과, 실제 uvicorn 서버에 smoke 18건 통과, 수집기 → 서버 → 저장 확인(가입 → 한 판 전송), 로컬 Postgres 16에서 16번 DB 시험 86개 통과(`TEST_DATABASE_URL=postgresql://…/eb_test16`, `TEST_ALLOW_STUB=1`).

못 한 것(팀 확인 필요):
1. **서버 런타임 저장소는 SQLite(개발용)** 입니다. 16번의 Supabase(Postgres) 스키마와 `edu_api16`의 저장 함수는 그대로 들어 있고 위처럼 따로 검증했지만, FastAPI 서버가 Supabase에 직접 쓰는 어댑터는 아직 없습니다. 실제 Supabase 프로젝트 적용·RLS 확인은 하지 않았습니다.
2. 품질 판정이 두 곳에 있습니다: `app/quality.py`(14번, 저장 응답의 보류 판정)와 `analysis03/quality07.py`(step03, `analysis_json`). 임계값은 비슷하지만 같은 코드는 아니니 팀이 기준을 하나로 정해야 합니다.
3. 가입 오류 응답 모양은 15번 원본(`{"error": 코드}`)을 유지했고, 게임 전송은 `{"ok": false, "error": {...}}`입니다. 팀 규격 확인 후 통일하세요. 가입 주소·응답 필드도 잠정입니다.
4. step03의 분포 점검·합성 생성(04~11번)과 `runs/` 결과물은 분석 서버 연결과 무관해 가져오지 않았습니다(원래 step03 폴더에 그대로 있음).
5. 실제 로그인(Supabase JWT) 연동, 브라우저 IndexedDB 동작은 이전과 같이 미검증입니다.
