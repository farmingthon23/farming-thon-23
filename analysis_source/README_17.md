# 17번 — 가입부터 게임 저장까지 연결 (보고)

개발용 익명 자료만 사용. 커밋·푸시·배포·메시지 전송·운영 DB 변경 없음. 공용 `USE_MOCK` 기본값은 건드리지 않았습니다.
다음 번호(18번)는 요청 전까지 실행하지 않습니다.

## 연결한 경로 (실제 / 모의)

```
게임 코드(주미, 수정 없음) ─ 자동 로봇(?auto=1) → game_end 의 session 파일   [실제 게임 코드, 시간 0.08배 속도]
  → web03/collector.mjs (기기 저장 대기열) → web03/sender.mjs → 실제 HTTP → FastAPI → 개발 SQLite → analysis03(step03) 통계
```
| 구간 | 실제 연결 | 모의·미확인 |
|---|---|---|
| 게임 → 기록 | 실제 게임 코드를 헤드리스 크롬에서 실행 | 사람 대신 로봇, `shared/session.js` 대신 `window.EduSession` 주입 |
| 기기 저장 | 실제 `collector.mjs` | 저장소는 `MemoryStore` (IndexedDB는 브라우저에서 미확인). '앱 다시 켜기'는 같은 저장소를 새 수집기로 여는 것 |
| 서버·DB | 실제 uvicorn + SQLite 파일 | Supabase 아님, 로그인은 개발용 모의 토큰(`dev:<id>`) |
| 분석 | 실제 `analysis03`(step03 06·07번) | 일반 속도 실제 기록 없음 → 시간만 1/0.08배 한 **모의 변형**으로 확인 |
| 사회보장 점수 | — | 계산기 모의(기본 '미산출', 일부 시험은 가짜 점수). 24번 전 실제 산식 없음 |

## 확인한 항목 (기대값 / 실측값 / 결과)

| 항목 | 기대 | 실측 | 결과 |
|---|---|---|---|
| 1. 한 판 대조 (seq_tap) | UUID·단계·폼·실행 번호·KST 날짜·본/연습 문항 수·문항별 정답·힌트·반응시간이 원본=저장=분석기 | 전부 일치 (HTTP 201, 대기 0) | 통과 |
| 2-a 같은 판 두 번 | DB 1건 | 201 → 이후 200 duplicate ×2, DB 1건 | 통과 |
| 2-b 저장 직후 응답 유실 | 유실 뒤 대기 1, 재전송 뒤 대기 0, DB 1건 | 1 → 0, 201 → 200 duplicate, 1건 | 통과 |
| 2-c 오프라인 종료 후 다음 날 전송 | 날짜는 시작일(KST) | 시작 `12-18T15:30Z` → 저장 `2026-12-19` | 통과(날짜 경과는 시뮬레이션) |
| 2-d 앞선 판의 늦은 도착 | 늦게 와도 저장, 진행 수치는 순번 복구 뒤 계산, 이력 중복 없음 | 2·3번 먼저 → 속도 수치 `pending`, 1번 늦게 도착 → `arrived_out_of_order`, `available`, 이력 3건, 재전송해도 동일 | 통과 |
| 3. 10종 개발용 기록 | 10종 모두 서버 DB 도착·원본과 일치 | 12판(10종 + rule_shift 2단계 + seq_tap 조기종료) 201, 불일치 0 | 통과 |
| 3-a seq_tap 조기 종료 | 보류 아님, `stopped_early_kept` 표시 | 표시됨 (수집기 수정 후) | 통과 |
| 3-b go_nogo 정상 무입력 | 정답·rt 비어 있음, 무응답 보류 아님 | 3건, `no_response_over_limit` 없음 | 통과 |
| 3-c rule_shift 1·4단계 | 전환 0회 / 1회 | `n_switch_trials` 0 / 1 | 통과 (기획안의 4~5단계 1회와 일치) |
| 3-d sound_same 편향 | 정상은 없음, 한쪽으로 몰리면 `response_bias` | 정상 0.5 → 없음, 변형(전부 같다) → 보류 | 통과(편향 판은 모의 변형) |
| 3-e 미수신 게임 | 성공으로 세지 않음 | 3종만 보내면 DB에도 3종 | 통과 |
| 4. 기존 CLI(audit11.py)와 비교 | 품질·사유·입력 오류 일치 | 12판 모두 같음 (`reports17/compare17_result.json`) | 통과 |
| 5. 가입 연결 | 가입 childId·학년이 세션 child_id·grade 로 이어짐 | 일치, 학년 불일치는 422 | 통과 |
| 5-a 다른 계정 같은 ID | 가입·전송 거절 | 가입 403 `child_not_allowed`, 전송 403, 저장 0건 | 통과 |
| 5-b 같은 사용자 재시도 | 건수 안 늘어남 | 연결 1·점수 1·판 1건 유지 | 통과 |
| 6. 가입 정보 유입 차단 | 게임 요청·오프라인 목록·DB(게임 표)에 없음 | 수집기가 제거, 서버는 붙어 오면 422 | 통과 |
| 통계 단계(분석 저장) | 분석 가능 판이 `analysis_json`에 저장 | 로봇 원본은 전부 '성급한 터치'로 보류(분석 미실행) → 일반 속도 모의 변형은 `eligible`, 직접 호출 결과와 동일 | 통과(변형) / 실제 일반 속도 기록은 **미확인** |
| 기존 Streamlit 화면 | — | 제공된 프로젝트에 없음 | **미확인** |

실제로 통과한 게임(서버 DB 도착 + 원본 일치): seq_tap, digit_back, sign_search, go_nogo, pattern_pick, rule_shift, word_pic, num_sense, sound_same, pic_match (모두 실제 게임 코드의 로봇 기록 기준). 미수신 게임은 없음.

## 오류가 난 첫 구간

- **웹 수집 구간(`web03/collector.mjs` 의 `payload()`) — 담당: 이진우(수집기).** 서버가 필수로 요구하는 `schema_version`을 요청에서 빼서 실제 게임 기록이 전부 `422 invalid_structure`로 거절됐습니다. 또 `stopped_early`도 빠져 조기 종료 표시가 사라졌습니다. → 두 항목을 포함하도록 수정, 기존 Node 시험 10개 유지.
- 그 뒤 구간(서버·DB·분석기)은 같은 입력으로 다시 돌려 통과.
- 참고(오류 아님): 게임 `summary.rt_median_ms`가 CLI 재계산과 0.5ms 다른 판이 2개 있습니다(게임은 반올림, CLI는 원값). 담당은 주미(게임 summary)이며 영향 없음.

## 확인·변경한 파일 (모두 `edu-bridge-merged` 안)

| 파일 | 내용 |
|---|---|
| `web03/collector.mjs` | **수정**: `schema_version`, `stopped_early` 포함 |
| `web03/scenario17.mjs` | 신규: 수집기·전송기를 실제 서버에 대고 실행하는 시나리오 |
| `app/store.py` | `list_session_json()` 추가 |
| `analysis03/progress.py` | 신규: DB 원본에서 진행 수치를 매번 다시 계산 (이력 중복 방지) |
| `tests/live17.py`, `tests/test_step17.py` | 신규: 실제 서버·수집기 연결 시험 11개 |
| `scripts/run_games17.py`, `scripts/compare17.py` | 신규: 게임 로봇 실행, 기존 CLI 비교 |
| `dev_records17/` | 개발용 게임 기록 12판 (실제 게임 코드 로봇 출력) |

## Windows PowerShell에서 다시 확인

```powershell
cd "C:\Users\joomi\OneDrive\바탕 화면\파밍톤\edu-bridge-merged"
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python -m pytest tests/test_step17.py        # 예상: 11 passed (node 22 필요)
python -m pytest                              # 예상: 162 passed, 65 skipped (DB 시험은 건너뜀)
node --test web03/test.mjs                    # 예상: pass 10, fail 0
python scripts/compare17.py ..\step03 reports17\my_compare.json   # 예상: 12줄 모두 '같음', 마지막 열 []
```
게임 기록을 새로 만들려면(선택): `pip install playwright; playwright install chromium; python scripts/run_games17.py ..\edu-bridge-web\child dev_records17_new haneul01 2`.
(`tests`의 시험은 `dev_records17/`의 기록을 쓰므로 위 선택 단계는 필요 없습니다.)

## 24번에서 산식을 연결한 뒤 다시 검증할 목록

1. 산식이 점수를 낼 때 `EDU_SCORE_KEYS`·`EDU_SCORE_ACTIVE_KEY`가 설정돼 가입이 성공하는가 (키가 없으면 가입 전체 취소).
2. 점수가 `child_support_scores`에 암호문으로만 있고, 게임 요청·오프라인 목록·`game_sessions`·`analysis_json`·로그·응답에 평문으로 없는가 (이번 시험에서는 가짜 점수 `0.4321`로 확인).
3. `supportTags` 원본이 어디에도 저장되지 않는가 (16번 정책) — 피드(공개 응답·카드 태그)에서 두 점수·내부 분류·지원 선택값이 나가지 않는가.
4. 산식 버전(`rule_version`)이 바뀔 때 기존 암호문 복호화가 되는가.
5. 같은 가입을 다시 보냈을 때 점수가 중복 계산·덮어쓰기 되지 않는가.

## 남은 문제

1. 실제 사람이 일반 속도로 한 기록이 없어 분석 통계 단계는 모의 변형으로만 확인했습니다. 로봇 원본은 시간이 0.08배라 전부 보류됩니다.
2. `collector.mjs`의 IndexedDB 구현, 실제 `shared/session.js` 연동, 여러 탭·기기 전환은 미확인입니다.
3. 서버 저장은 SQLite(개발용)이고 Supabase 직접 연결은 아직 없습니다 (이전 README 참고).
4. 서버(`app/quality.py`)와 step03(`quality07.py`)의 품질 판정이 두 곳에 있습니다. 이번 12판에서는 사유 이름만 다르고(`early_touch_over_limit` / `fast`) 결론(보류/제외)은 같았습니다.

## 내가 지금 확인할 한 가지

`web03/collector.mjs`에 넣은 `schema_version`·`stopped_early` 수정이 팀 `shared/`의 실제 수집 코드(이벤트 이름·필드)와도 맞는지 — 이 수집기는 개발용 독립 모듈이라, 팀 계약 파일과 대조하는 건 직접 확인이 필요합니다.
