"""17번: 저장된 한 판들에서 진행 수치(단계·몇 판 만에 클리어)를 '매번 처음부터' 다시 계산한다.

- 진행 수치는 따로 쌓아 두는 값이 아니라 DB 의 원본 기록에서 계산한다. 그래서 같은 판이 두 번 도착해도(DB 에는 한 건)
  늦은 판이 도착해 빠졌던 순번이 채워져도, 이력이 두 번 올라가지 않는다.
- 순번이 비어 있는 동안(1, 3 만 도착)에는 quality07.history 가 속도 지표를 '보류(pending)'로 두고,
  빈 순번이 채워지면 '사용 가능(available)'으로 바뀐다.
"""
from __future__ import annotations

from typing import Any, Dict, List

from .quality07 import assess, history
from .session_reader import normalize


def recompute_progress(raw_sessions: List[Dict[str, Any]]) -> Dict[str, Any]:
    rows = [assess(normalize(s)) for s in raw_sessions]
    return {"sessions": len(rows), "history": history(rows, complete=True)}
