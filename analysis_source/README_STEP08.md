# STEP 08 (24~26)
개발용 독립 구현. 실제 팀 산식/카드 유형/화면/동의 저장소 미확정. 운영 앱 변경 없음.
- recommend.py: 모의 산식, 분류, 카드 정렬, 공개 JSON, 관찰 필드 선택.
- service.py: 기존 SQLite/AES-GCM 가입 및 조회 연결. 점수 경계와 동의는 시험 호출자가 주입. 추론도 시험 호출자가 주입하므로 운영에 연결하지 말 것.
- mock_api.py: 합성 HTTP 시험 전용. 인증 콜백은 실제 인증이 아님.
- 실제 카드 URL 검증/공식 기관 목록, 태그 승인, 동의 철회 저장, 아동별 추론 출처 검증, 보호자 리포트 실제 집계, 페이지 정책, 브라우저 저장 카드 및 팀 화면 연동은 미완료.
- STEP07 최종 AUROC는 미측정 유지. 모델 재학습 없음.
- UTF-8 read_text 기본 호출을 명시적 인코딩으로 변경.

PowerShell (한 줄씩):
```
py -3.12 -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest step08/test_step08.py step07/test_step07.py step06/test_step06.py -v
python -m unittest discover -s step05/tests -v
```

## v2 보완 및 실제 실행 결과
- 24: verified.py의 verified_mode는 합성 원본에서 기존 모델로 직접 추론하며 아동 ID, 학년 충돌, 기록 기간, 동의를 검사한다. 단일 기록 개발용이며 운영 집계 방식 미정. 기존 service.internal_mode는 직접 주입 시험용으로만 유지.
- 25: 추천 감사값(실제 비율, 부족 사유), 태그/호스트 허용 목록 옵션, 잘못된 URL 방어, 시험용 가중치/상한 설정 추가. 허용 목록은 운영 합의 필요. 숏폼 선택은 기존 시험용 인자이며 실제 저장/철회 연동 미완료.
- 26: feed_contract.mjs는 독립 화면 계약 어댑터로 순서 및 ID 유지, 내부 필드 및 중복 거부. 실제 팀 화면은 미제공. mock_api는 운영에 등록하지 않음.
- 기존 get_child_link 조회에 grade_conflict 포함. 모델 재학습 및 최종 시험 평가 없음.
- 로컬 pytest 214 통과, 43 건 건너뜀, 7 subtests 통과. step05 unittest 108 통과. STEP08 단독 25 통과. Node 화면 계약 3 통과, 기존 web03 테스트 실패 0.
- PostgreSQL RLS 파일은 psycopg 미설치로 수집 불가하여 별도 제외. 운영 DB, 실제 카드 목록, 실제 브라우저 및 실자료는 검증하지 않음. 완료율 산정에서 제외.
- Windows 추가 검증: `python -m pytest step08 -v` 및 `node --test step08/feed_contract.test.mjs`.
- 다음 확인: 팀의 운영 산식, 모델 결합 기준, 카드 유형/허용 태그/공식 주소, 실제 피드 경로와 동의 저장 정책.
