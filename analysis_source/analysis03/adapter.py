"""step03(앞단 분석)을 서버의 분석 연결부(ANALYSIS_ENTRYPOINT)에 꽂는 어댑터.

서버는 검증을 마친 한 판(dict)을 넘긴다. 여기서는 step03 의 읽기(06번 session_reader)와
품질·진행 판정(07번 quality07)만 돌리고, 결과를 DB 의 analysis_json 칸에 저장할 수 있는 dict 로 돌려준다.
- 원본 세션은 수정하지 않는다 (normalize 는 복사본을 만든다).
- 해석 결과는 게임 화면으로 돌려보내지 않는다 (app/routers/sessions.py 가 상태만 응답한다).
- 예외가 나도 서버는 저장을 취소하지 않는다 (analysis_hooks.run_pipeline 이 삼킨다).
"""
from __future__ import annotations

from typing import Any, Dict

from .quality07 import C as QUALITY_CONFIG, assess
from .session_reader import normalize

ENTRYPOINT = "analysis03.adapter:analyze_session"


def analyze_session(session: Dict[str, Any]) -> Dict[str, Any]:
    read = normalize(session)
    return {
        "norm_version": "step03/quality-" + str(QUALITY_CONFIG.get("version", "unknown")),
        "input_valid": read["valid"],
        "input_errors": read["errors"],
        "input_warnings": read["warnings"],
        "korean_date": read["korean_date"],
        "quality": assess(read),
    }
