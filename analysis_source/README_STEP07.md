# STEP 07 (23번)
Windows PowerShell: 최상위 step07 폴더에서 Python 3.12 가상환경을 사용한다.
```
py -3.12 -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m step07.evaluate
python -m pytest step07/test_step07.py step06/test_step06.py -q
python -m unittest discover -s step05/tests -q
```
기존 모델은 변경하지 않았다. 최종 시험 자료는 열지 않았다. 기존 생성기에는 시나리오 예시가 있지만 고정 모델의 첫 판 조건에 맞는 독립 평가 정답표를 확인하지 못했다. 따라서 23번 지시에 따라 최종 AUROC는 null이다. 0.80은 합성 목표이며 측정값이 아니다. 양성/음성/보류 및 실제 오탐/누락 수는 미확인이다. 단위 시험 혼동행렬은 모의 숫자이다. 빠르고 정확한 기능 검산 사례는 별도 생성했고 평가 자료가 아니다. 실제 게임, 팀 최신 명세, 외부 서버는 미검증이다. 다른 학년/게임 모델도 미검증이다. report.json 참조. 다음 단계는 실행하지 않았다.
발표: 합성 자료로 이상 패턴 점수와 AUROC 계산 기능을 검산했다. 독립 평가표가 없어 모델의 구분 성능과 실제 아동에 대한 정확도는 확인하지 않았다.
