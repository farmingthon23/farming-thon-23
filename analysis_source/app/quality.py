"""저장 가능 여부와 분석 가능 여부를 나눈다.

구조가 올바른 한 판은 항상 저장한다. 여기서는 '분석에 쓸 수 있는가'(hold_reasons)와
'진행 지표(단계 도달 등)에 쓸 수 있는가'(progress_hold_reasons)만 표시한다.
기준은 어려움 판정 기준 명세 7장(초안)이며 임계값은 config.QualityThresholds 에 있다.
"""
from __future__ import annotations

from typing import Any, Dict, List

from . import constants as C
from .config import QualityThresholds
from .verify import main_trials


def assess(session: Dict[str, Any], th: QualityThresholds, verification: Dict[str, Any],
           numbering_conflict: bool) -> Dict[str, Any]:
    hold: List[str] = []         # 분석 보류 사유
    progress_hold: List[str] = []  # 진행 지표 보류 사유
    notes: List[str] = []        # 보류는 아니지만 알아 둘 표시

    m = main_trials(session)
    n = len(m)
    expected = C.expected_trials_for(session["game_id"], session["level"])

    if session["status"] == "abandoned":
        hold.append("abandoned")             # 이탈 로그는 저장하되 판정에서 제외 (명세 7장)
        progress_hold.append("abandoned")
    if session.get("stopped_early") is True:
        if session["game_id"] in C.STOP_EARLY_GAMES:
            notes.append("stopped_early_kept")   # ①②: 어려움 신호일 수 있어 제외하지 않고 표시만
        else:
            notes.append("stopped_early_unexpected_game")
    elif session["status"] == "completed" and n < expected * th.min_played_ratio:
        hold.append("too_few_trials")
    if session["status"] == "abandoned" and n >= expected * th.min_played_ratio:
        notes.append("abandoned_but_many_trials")

    if n:
        early = sum(1 for t in m if t.get("rt_ms") is not None and t["rt_ms"] < th.early_touch_ms)
        if early / n > th.early_touch_max_ratio:
            hold.append("early_touch_over_limit")
        no_resp = sum(1 for t in m if t["result"] in ("timeout", "skipped"))
        if no_resp / n > th.no_response_max_ratio:
            hold.append("no_response_over_limit")

    if session["game_id"] == "sound_same":
        rb = (session.get("summary") or {}).get("response_bias")
        if isinstance(rb, (int, float)) and not isinstance(rb, bool) and \
                (rb > th.response_bias_high or rb < th.response_bias_low):
            hold.append("response_bias")

    dev = session.get("device")
    if not (isinstance(dev, dict) and isinstance(dev.get("screen_w_px"), int) and isinstance(dev.get("screen_h_px"), int)):
        notes.append("coordinate_metrics_excluded")   # 좌표 기반 지표만 제외 (판정 보류는 아님)

    if numbering_conflict:
        progress_hold.append("session_no_duplicate")
    if verification["progress_affected"]:
        progress_hold.append("server_recompute_mismatch")
    if verification["missing_level_result_fields"]:
        notes.append("level_result_fields_missing")

    return {
        "analysis": {"eligible": not hold, "status": "eligible" if not hold else "held", "hold_reasons": hold},
        "progress_metrics": {"status": "ok" if not progress_hold else "hold", "hold_reasons": progress_hold},
        "notes": notes,
    }
