# STEP 06 (21–22)
기존 STEP05 유지. Python 3.13 환경에서 실행. PowerShell에서 압축 해제 후 step06 루트 폴더를 열고:
```powershell
python -m pip install -r requirements-dev.txt
python -m step06.train
python -m pytest step06/test_step06.py -v
python -m unittest discover -s step05/tests -v
python -m pytest tests --ignore=tests/supabase16/test_rls_db.py
$env:ANALYSIS_ENTRYPOINT = 'step06.server_adapter:analyze_session'
python -m uvicorn app.asgi:app --port 8000
```
학습은 명시적 train 명령에서만 실행. 모델 파일은 직접 생성한 신뢰 가능한 것만 로드. 기존 9명 입력표는 학습 불충분. 별도 개발용 생성기로 초3 seq_tap 1단계 첫 판 60명 학습, 6명 조정. 실제 기록은 차단. 시간 지표는 합성 시연에만 사용하며 운동 기준 미검증. 기존 test 집합을 학습/평가에 사용하지 않음. AUROC 미실행. 다른 게임/단계/버전은 보류. 내부 점수는 공개 API로 반환하지 않도록 기존 분석 훅 사용. 아동 단위 결합 및 Q 분류는 보류. 브라우저/실제 Supabase/실제 게임/자동 이력 연동은 미검증. 기존 DB RLS 시험 제외. 신규 15, 기존 Python 108 및 서버 165, Node 10 통과; 서버 43 skip, 7 subtests 통과. 실제 자료 및 실연동은 완료율에 미포함. 모델의 규칙 불일치 양방향 및 화면 검산은 추가 확인 필요.
