"""서버 독립 검산.

게임(engine.js)이 보낸 level_result / summary 를 믿지 않고 trials 로 다시 계산해 비교한다.
원본은 고치지 않는다. 차이는 mismatches 로만 남긴다.
계산식은 engine.js 의 evaluate()/summarize() 와 같은 정의를 따른다.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from . import constants as C
from .config import QualityThresholds


def _round3(x: float) -> float:
    return math.floor(x * 1000 + 0.5) / 1000      # JS 의 +x.toFixed(3) 와 같은 반올림(0.5 올림)


def _js_round(x: float) -> int:
    return int(math.floor(x + 0.5))               # Math.round: 0.5 는 올림


def median_ms(values: List[float]) -> Optional[int]:
    """engine.js median(): 짝수 개면 가운데 두 값의 평균을 반올림한다."""
    b = sorted(values)
    if not b:
        return None
    m = len(b) // 2
    return b[m] if len(b) % 2 else _js_round((b[m - 1] + b[m]) / 2)


def _mode(items: List[str]) -> Optional[str]:
    counts: Dict[str, int] = {}
    for x in items:
        counts[x] = counts.get(x, 0) + 1
    best, n = None, 0
    for k, c in counts.items():
        if c > n:
            best, n = k, c
    return best


def main_trials(session: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [t for t in session["trials"] if not t.get("is_practice")]


def recompute(session: Dict[str, Any], th: QualityThresholds) -> Dict[str, Any]:
    """trials 로 클리어 판정과 요약 지표를 다시 계산한다."""
    m = main_trials(session)
    expected = C.expected_trials_for(session["game_id"], session["level"])
    hint_used = any(t["hint_count"] > 0 for t in m)
    first_ok = sum(1 for t in m if t["is_correct_first"])
    acc_all = _round3(first_ok / expected) if expected else 0.0
    finished = session["status"] == "completed" and len(m) >= expected
    passed = finished and not hint_used and acc_all >= th.pass_acc
    level = session["level"]
    level_result = {
        "passed": passed, "finished": finished, "hint_used": hint_used,
        "first_try_acc": acc_all, "expected_trials": expected, "played_trials": len(m),
        "level": level, "next_level": min(C.MAX_LEVEL, level + 1) if passed else level,
        "max_level_cleared": passed and level == C.MAX_LEVEL,
    }

    acc_pool = [t for t in m if not (t.get("extra") or {}).get("excluded_from_accuracy")]
    first_ok_loaded = [t for t in m if t["is_correct_first"] and isinstance(t.get("load"), (int, float))
                       and not isinstance(t.get("load"), bool)]
    rts = [t["rt_ms"] for t in m if t.get("rt_ms") is not None and t["rt_ms"] >= th.early_touch_ms]
    errs = [e for t in m for e in t["error_type"]]
    summary = {
        "n_trials": len(m),
        "accuracy_rate": _round3(sum(1 for t in acc_pool if t["is_correct_first"]) / len(acc_pool)) if acc_pool else None,
        "rt_median_ms": median_ms(rts),
        "hint_rate": _round3(sum(1 for t in m if t["hint_count"] > 0) / len(m)) if m else None,
        "max_load": max((t["load"] for t in first_ok_loaded), default=None),
        "top_error_type": _mode(errs),
    }
    return {"level_result": level_result, "summary": summary}


def _same(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return a is b or a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= 0.0011
    return a == b


def compare(session: Dict[str, Any], server: Dict[str, Any]) -> Dict[str, Any]:
    """클라이언트 값과 서버 재계산 값을 비교한다.

    level_result 차이는 '진행 지표'에 영향을 주므로 별도로 표시한다.
    summary 의 rt_median 은 시간 배속(자동 로봇)에서 기준이 달라질 수 있어 참고용이다.
    """
    mismatches: List[Dict[str, Any]] = []
    client_lr = session.get("level_result") or {}
    client_sm = session.get("summary") or {}
    lr_keys = ("passed", "finished", "hint_used", "first_try_acc", "expected_trials",
               "played_trials", "level", "next_level", "max_level_cleared")
    for k in lr_keys:
        if k in client_lr and not _same(client_lr[k], server["level_result"][k]):
            mismatches.append({"scope": "level_result", "field": k,
                               "client": client_lr[k], "server": server["level_result"][k]})
    for k, sv in server["summary"].items():
        if k in client_sm and not _same(client_sm[k], sv):
            mismatches.append({"scope": "summary", "field": k, "client": client_sm[k], "server": sv})
    missing = [k for k in lr_keys if k not in client_lr]
    return {
        "status": "match" if not mismatches else "mismatch",
        "mismatches": mismatches,
        "progress_affected": any(x["scope"] == "level_result" for x in mismatches),
        "missing_level_result_fields": missing,
        "server_level_result": server["level_result"],
        "server_summary": server["summary"],
    }
