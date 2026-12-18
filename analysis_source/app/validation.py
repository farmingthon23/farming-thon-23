"""한 판 JSON 구조 검사.

- 잘못된 요청(구조·타입·범위 오류)은 issues 목록으로 모아 422 로 돌려준다.
- 저장은 가능하지만 분석에는 쓰기 어려운 경우는 여기서 막지 않는다 (quality.py 가 따로 표시).
- day_index, event_id, variant_id 는 레거시 필드라서 필수로 요구하지 않는다.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from . import constants as C

_UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
_ISO_UTC = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(\.\d{1,6})?Z$")
_CHILD_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
KST = timezone(timedelta(hours=9))   # 한국은 서머타임이 없어 고정 +9시간으로 충분하다


def _norm_key(k: str) -> str:
    return k.replace("_", "").replace("-", "").lower()


def is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def parse_started_at(text: str) -> Optional[datetime]:
    """'2026-12-18T15:48:35.381Z' 형식만 허용한다. 실패하면 None."""
    m = _ISO_UTC.match(text)
    if not m:
        return None
    try:
        y, mo, d, h, mi, s = (int(m.group(i)) for i in range(1, 7))
        frac = m.group(7)
        micro = int(round(float(frac) * 1_000_000)) if frac else 0
        return datetime(y, mo, d, h, mi, s, micro, tzinfo=timezone.utc)
    except ValueError:
        return None


def kst_date(dt: datetime) -> str:
    """started_at 의 한국 날짜 (YYYY-MM-DD)."""
    return dt.astimezone(KST).strftime("%Y-%m-%d")


def find_forbidden_keys(body: Any) -> List[str]:
    """게임 기록에 들어오면 안 되는 키의 경로 목록."""
    found: List[str] = []

    def walk(node: Any, path: str, top: bool) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                nk = _norm_key(str(k))
                here = f"{path}.{k}" if path else str(k)
                if nk in C.FORBIDDEN_KEYS_ANYWHERE or (top and (nk in C.FORBIDDEN_KEYS_TOP or str(k) in C.FORBIDDEN_RAW_TOP)):
                    found.append(here)
                elif re.search(r"(social|welfare|security|support).*score", nk):
                    found.append(here)
                walk(v, here, False)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{path}[{i}]", False)

    walk(body, "", True)
    return found


def detect_wrong_payload(body: Dict[str, Any]) -> Optional[str]:
    """가입 요청이나 피드 응답처럼 보이면 종류를 돌려준다."""
    keys = {_norm_key(k) for k in body.keys()}
    if "sessionid" in keys or "trials" in keys or "gameid" in keys:
        return None
    if len(keys & C.SIGNUP_KEYS) >= 2:
        return "signup_request"
    if keys & C.FEED_KEYS:
        return "feed_response"
    return None


class _Issues:
    def __init__(self) -> None:
        self.items: List[Dict[str, str]] = []

    def add(self, path: str, code: str, message: str) -> None:
        if len(self.items) < 50:   # 오류가 너무 많으면 앞의 50개만 알려 준다
            self.items.append({"path": path, "code": code, "message": message})


def _need(d: Dict[str, Any], key: str, path: str, iss: _Issues) -> bool:
    if key not in d:
        iss.add(f"{path}{key}", "required", "필수 항목이 없습니다")
        return False
    return True


def _int_field(d, key, path, iss, lo=None, hi=None, nullable=False, required=True) -> None:
    if key not in d:
        if required:
            iss.add(f"{path}{key}", "required", "필수 항목이 없습니다")
        return
    v = d[key]
    if v is None and nullable:
        return
    if not is_int(v):
        iss.add(f"{path}{key}", "type", "정수여야 합니다")
        return
    if lo is not None and v < lo:
        iss.add(f"{path}{key}", "range", f"{lo} 이상이어야 합니다")
    if hi is not None and v > hi:
        iss.add(f"{path}{key}", "range", f"{hi} 이하여야 합니다")


def validate_session(body: Any, linked_grade: Optional[int], max_trials: int) -> List[Dict[str, str]]:
    """구조 검사. 문제가 없으면 빈 목록."""
    iss = _Issues()
    if not isinstance(body, dict):
        iss.add("", "type", "한 판 객체(JSON object)여야 합니다")
        return iss.items

    # --- 세션 필드 ---
    for key in ("schema_version", "app_version"):
        if _need(body, key, "", iss) and not (isinstance(body[key], str) and body[key].strip()):
            iss.add(key, "type", "비어 있지 않은 문자열이어야 합니다")
    if _need(body, "session_id", "", iss) and not (isinstance(body["session_id"], str) and _UUID.match(body["session_id"])):
        iss.add("session_id", "format", "UUID 형식이어야 합니다")
    if _need(body, "child_id", "", iss) and not (isinstance(body["child_id"], str) and _CHILD_ID.match(body["child_id"])):
        iss.add("child_id", "format", "영문·숫자·-·_ 64자 이하의 익명 코드여야 합니다")

    if _need(body, "grade", "", iss):
        g = body["grade"]
        if not is_int(g) or not 1 <= g <= 3:
            iss.add("grade", "range", "1~3 정수여야 합니다 (로그인 때 입력한 학년)")
        elif linked_grade is not None and g != linked_grade:
            iss.add("grade", "mismatch", "서버에 연결된 자녀의 학년과 다릅니다")

    gid = body.get("game_id")
    if _need(body, "game_id", "", iss):
        if gid not in C.GAME_DOMAIN:
            iss.add("game_id", "enum", "알 수 없는 게임 ID입니다")
            gid = None
    if _need(body, "domain", "", iss):
        if body["domain"] not in C.DOMAINS:
            iss.add("domain", "enum", "알 수 없는 영역입니다")
        elif gid and C.GAME_DOMAIN[gid] != body["domain"]:
            iss.add("domain", "mismatch", f"{gid} 의 영역은 {C.GAME_DOMAIN[gid]} 입니다")

    _int_field(body, "level", "", iss, 1, C.MAX_LEVEL)
    if _need(body, "form_id", "", iss) and body["form_id"] not in C.FORMS:
        iss.add("form_id", "enum", "A, B, C 중 하나여야 합니다")
    _int_field(body, "session_no_overall", "", iss, 1)
    _int_field(body, "session_no_game", "", iss, 1)
    if is_int(body.get("session_no_overall")) and is_int(body.get("session_no_game")) \
            and body["session_no_game"] > body["session_no_overall"]:
        iss.add("session_no_game", "mismatch", "게임별 실행 번호가 전체 실행 번호보다 클 수 없습니다")

    if _need(body, "started_at", "", iss):
        if not (isinstance(body["started_at"], str) and parse_started_at(body["started_at"])):
            iss.add("started_at", "format", "ISO 8601 UTC(예: 2026-12-18T10:21:05.312Z)여야 합니다")
    _int_field(body, "duration_ms", "", iss, 0)
    if _need(body, "status", "", iss) and body["status"] not in C.STATUSES:
        iss.add("status", "enum", "completed 또는 abandoned 여야 합니다")
    if "stopped_early" in body and not isinstance(body["stopped_early"], bool):
        iss.add("stopped_early", "type", "true/false 여야 합니다")
    _int_field(body, "motor_baseline_ms", "", iss, 1, nullable=True, required=False)

    if "device" in body and not isinstance(body["device"], dict):
        iss.add("device", "type", "객체여야 합니다")
    for key in ("level_result", "summary"):
        if _need(body, key, "", iss) and not isinstance(body[key], dict):
            iss.add(key, "type", "객체여야 합니다")

    # --- 문항 ---
    if not _need(body, "trials", "", iss):
        return iss.items
    trials = body["trials"]
    if not isinstance(trials, list):
        iss.add("trials", "type", "배열이어야 합니다")
        return iss.items
    if len(trials) > max_trials:
        iss.add("trials", "range", f"문항은 {max_trials}개 이하여야 합니다")
        return iss.items
    if body.get("status") == "completed" and len(trials) == 0:
        iss.add("trials", "empty", "완료된 판인데 문항이 없습니다")

    last_no = 0
    session_level = body.get("level") if is_int(body.get("level")) else None
    for i, t in enumerate(trials):
        p = f"trials[{i}]."
        if not isinstance(t, dict):
            iss.add(f"trials[{i}]", "type", "객체여야 합니다")
            continue
        _int_field(t, "trial_no", p, iss, 1)
        if is_int(t.get("trial_no")):
            if t["trial_no"] <= last_no:
                iss.add(p + "trial_no", "order", "문항 번호는 앞 문항보다 커야 합니다 (중복·역순 금지)")
            last_no = max(last_no, t["trial_no"])
        _int_field(t, "level", p, iss, 1, C.MAX_LEVEL)
        if session_level is not None and is_int(t.get("level")) and t["level"] != session_level:
            iss.add(p + "level", "mismatch", "한 판은 한 단계만 푸는데 세션 단계와 다릅니다")
        if _need(t, "item_id", p, iss) and not (isinstance(t["item_id"], str) and t["item_id"]):
            iss.add(p + "item_id", "type", "문자열이어야 합니다")
        if _need(t, "is_practice", p, iss) and not isinstance(t["is_practice"], bool):
            iss.add(p + "is_practice", "type", "true/false 여야 합니다")
        if "load" in t and not (t["load"] is None or is_num(t["load"])):
            iss.add(p + "load", "type", "숫자여야 합니다")
        if "load_unit" in t and not (t["load_unit"] is None or isinstance(t["load_unit"], str)):
            iss.add(p + "load_unit", "type", "문자열이어야 합니다")
        _int_field(t, "presented_at_ms", p, iss, 0)
        _int_field(t, "input_enabled_at_ms", p, iss, 0)
        if is_int(t.get("presented_at_ms")) and is_int(t.get("input_enabled_at_ms")) \
                and t["input_enabled_at_ms"] < t["presented_at_ms"]:
            iss.add(p + "input_enabled_at_ms", "order", "입력 가능 시점이 제시 시작보다 빠를 수 없습니다")
        _int_field(t, "rt_ms", p, iss, 0, nullable=True)
        if _need(t, "is_correct_first", p, iss) and not isinstance(t["is_correct_first"], bool):
            iss.add(p + "is_correct_first", "type", "true/false 여야 합니다")
        if _need(t, "result", p, iss) and t["result"] not in C.RESULTS:
            iss.add(p + "result", "enum", "알 수 없는 문항 결과입니다")
        _int_field(t, "wrong_count", p, iss, 0)
        _int_field(t, "hint_count", p, iss, 0)
        _int_field(t, "hint_level_max", p, iss, 0, 3)
        _int_field(t, "retry_count", p, iss, 0)
        _int_field(t, "rt_after_help_ms", p, iss, 0, nullable=True)
        if _need(t, "error_type", p, iss):
            et = t["error_type"]
            if not (isinstance(et, list) and all(isinstance(x, str) for x in et)):
                iss.add(p + "error_type", "type", "문자열 배열이어야 합니다")
        if "extra" in t and not isinstance(t["extra"], dict):
            iss.add(p + "extra", "type", "객체여야 합니다")
    return iss.items
