"""06~08번 분석 함수 연결부.

이 폴더에는 06~08번 구현이 없어서 '모듈:함수' 형태의 설정값(ANALYSIS_ENTRYPOINT)으로
연결하게 만들었다. 연결 함수는 (session: dict) -> dict 를 받아 해석 결과를 돌려준다.
- 원본(raw)은 건드리지 않고, 결과는 별도 칸(analysis_json)에 저장한다.
- 분석이 실패해도 한 판 저장은 취소하지 않는다.
- 해석 결과(z점수·수준 등)는 게임 화면으로 돌려보내지 않는다 (아이에게 점수 표를 보여 주지 않는 원칙).
"""
from __future__ import annotations

import importlib
from typing import Any, Callable, Dict, Optional


def load_pipeline(entrypoint: Optional[str]) -> Optional[Callable[[Dict[str, Any]], Dict[str, Any]]]:
    """'패키지.모듈:함수' 문자열을 함수로 바꾼다. 비어 있으면 None(미연결)."""
    if not entrypoint:
        return None
    mod_name, _, fn_name = entrypoint.partition(":")
    if not mod_name or not fn_name:
        raise ValueError("ANALYSIS_ENTRYPOINT 형식은 '모듈경로:함수이름' 입니다")
    fn = getattr(importlib.import_module(mod_name), fn_name)
    if not callable(fn):
        raise ValueError("ANALYSIS_ENTRYPOINT 가 함수를 가리키지 않습니다")
    return fn


def run_pipeline(fn: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]], session: Dict[str, Any],
                 eligible: bool) -> Dict[str, Any]:
    """분석 함수를 호출하고 상태를 돌려준다. 예외는 삼켜서 상태에만 남긴다."""
    if fn is None:
        return {"pipeline": "not_connected", "result": None, "version": None}
    if not eligible:
        return {"pipeline": "skipped_held", "result": None, "version": None}
    try:
        result = fn(session)
    except Exception as exc:                       # 분석 오류가 저장을 막으면 안 된다
        return {"pipeline": "error", "result": None, "version": None, "error_type": type(exc).__name__}
    version = result.get("norm_version") if isinstance(result, dict) else None
    return {"pipeline": "ok", "result": result, "version": version}
