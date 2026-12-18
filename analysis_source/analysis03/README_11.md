# 11번 개발자 검산
PowerShell에서 step11 폴더를 열고 `python -m unittest discover -s tests -v`, `python audit11.py` 실행. 개별 익명 세션은 `python audit11.py --input analyzer_samples/seq_tap_completed.session.json --output one11.json`.
기존 파일은 보존했다. analyzer_samples README에 따르면 실제 게임 출력 형식의 자동 로봇 로그 3개이며 실제 아동 자료가 아니다. 품질 제외를 유지한다. 원시 진단과 분석 가능 지표를 분리한다. seq_tap 완료판 원본 RT 300ms, 원시 중앙값 4ms 차이는 팀 확인 필요. rule_shift 원본 전환 비용 -8ms는 품질 제외로 분석값 없음. 학년 조회 미확인. 기존 legacy 입력 회귀 확인, 동일 판의 legacy 변환 자료 및 Streamlit 화면/메뉴는 미제공으로 미확인. 실제 게임 코드 및 일반 속도 개발용 로그가 필요하다. 600명 생성 및 학습은 실행하지 않았다.
