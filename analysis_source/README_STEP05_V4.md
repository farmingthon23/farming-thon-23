# step 18-20 v4 / step04 기반
14~17 원본을 유지하고 step05 패키지와 테스트를 추가했다. 기본 분석 설정은 17번과 동일하다. PowerShell에서 step04 폴더를 열고:

```powershell
python -m pip install -r requirements-dev.txt
python -m step05.analysis05 --output step05/report05.json
python -m unittest discover -s step05/tests -v
python -m pytest tests/test_step05_bridge.py -v
python -m pytest tests --ignore=tests/supabase16/test_rls_db.py
node --test web03/test.mjs
```

05 서버 분석을 켜려면 `$env:ANALYSIS_ENTRYPOINT = 'step05.server_adapter:analyze_session'` 후 서버 실행. 기본값은 변경하지 않았다. 내부 `step05.db_bridge.analyze_history(store, child_id)`는 17번 DB 원본을 읽고 진행 이력 및 판별 지표를 재계산한다. 공개 API 없음. 호출자는 접근 권한을 확인해야 한다. 규준 및 문진 연결 전 종합 판정은 hold. 실제 데이터, Supabase, 자동 누적 판정 및 품질 정책 통일은 미검증/미완료. 시험 결과 165 서버 통과, 43 skip, 7 subtests, 108 독립 통과, Node 10 통과. RLS 파일 제외. 기존 17번 문서의 경로는 원본 그대로이며 새 루트는 step04.
