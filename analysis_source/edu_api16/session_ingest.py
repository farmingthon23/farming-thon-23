"""게임 한 판 전송 (POST /api/v1/sessions 의 저장부). 보호자 가입과는 별도 경로.

흐름: 형식 검사 → (서버가) 로그인 보호자와 child_id 연결 확인 → 연결에서 grade 확정
      → DB 함수 eb_ingest_game_session 한 번 호출 (한 트랜잭션).
"""
import hashlib
import json
import re
from datetime import datetime

from .errors import NotAuthorizedError, ValidationFailed

GAME_DOMAIN = {
    "seq_tap": "working_memory", "digit_back": "working_memory",
    "sign_search": "attention", "go_nogo": "attention",
    "pattern_pick": "reasoning", "rule_shift": "reasoning",
    "word_pic": "learning", "num_sense": "learning",
    "sound_same": "perception", "pic_match": "perception",
}
RESULTS = {"correct_first", "correct_after_hint", "correct_after_retry", "failed", "skipped", "timeout"}
UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
TZ_RE = re.compile(r"(Z|[+-]\d{2}:?\d{2})$")
MAX_TRIALS = 80                      # 한 판 최대 문항 수(연습 포함) 방어선. 실제는 10~20개
MAX_PAYLOAD_BYTES = 2_000_000


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def validate_session_payload(p):
    """명세 3장 기준 형식 검사. 오류 목록을 돌려준다 (비어 있으면 통과)."""
    e = []
    if not isinstance(p, dict):
        return ["payload: 객체여야 함"]
    for k in ("schema_version", "session_id", "child_id", "game_id", "domain", "level", "form_id",
              "session_no_overall", "session_no_game", "started_at", "status", "level_result", "trials"):
        if k not in p:
            e.append(f"{k}: 필수")
    if e:
        return e
    if not (isinstance(p["session_id"], str) and UUID_RE.match(p["session_id"])):
        e.append("session_id: UUID 형식")
    if not (isinstance(p["child_id"], str) and re.fullmatch(r"[A-Za-z0-9_-]{3,64}", p["child_id"])):
        e.append("child_id: 익명 코드 형식")
    if p["game_id"] not in GAME_DOMAIN:
        e.append("game_id: 10종 중 하나")
    elif p["domain"] != GAME_DOMAIN[p["game_id"]]:
        e.append("domain: game_id 와 맞지 않음")
    if not (_is_int(p["level"]) and 1 <= p["level"] <= 10):
        e.append("level: 1~10")
    if p["form_id"] not in ("A", "B", "C"):
        e.append("form_id: A/B/C")
    for k in ("session_no_overall", "session_no_game"):
        if not (_is_int(p[k]) and p[k] >= 1):
            e.append(f"{k}: 1 이상 정수")
    if p.get("grade") is not None and not (_is_int(p["grade"]) and 1 <= p["grade"] <= 3):
        e.append("grade: null 또는 1~3")
    ts = p["started_at"]
    if not (isinstance(ts, str) and TZ_RE.search(ts)):
        e.append("started_at: 시간대가 있는 ISO 8601")
    else:
        try:
            datetime.fromisoformat(ts.replace("Z", "+00:00"))
        except ValueError:
            e.append("started_at: 날짜 형식 오류")
    if not isinstance(p["level_result"], dict):
        e.append("level_result: 객체")
    if "summary" in p and not isinstance(p["summary"], dict):
        e.append("summary: 객체")
    tr = p["trials"]
    if not isinstance(tr, list) or len(tr) > MAX_TRIALS:
        return e + [f"trials: 배열(최대 {MAX_TRIALS})"]
    seen = set()
    for i, t in enumerate(tr):
        w = f"trials[{i}]"
        if not isinstance(t, dict):
            e.append(f"{w}: 객체"); continue
        n = t.get("trial_no")
        if not (_is_int(n) and n >= 1):
            e.append(f"{w}.trial_no: 1 이상 정수")
        elif n in seen:
            e.append(f"{w}.trial_no: 판 안에서 중복")    # 판 내 문항 키는 trial_no
        else:
            seen.add(n)
        if not isinstance(t.get("item_id"), str):
            e.append(f"{w}.item_id: 문자열")
        if not isinstance(t.get("is_practice"), bool):
            e.append(f"{w}.is_practice: bool")
        if t.get("result") not in RESULTS:
            e.append(f"{w}.result: 허용 값 아님")
        if not (_is_int(t.get("hint_level_max", 0)) and 0 <= t.get("hint_level_max", 0) <= 3):
            e.append(f"{w}.hint_level_max: 0~3")
    return e


def canonical_sha256(payload):
    """같은 내용이면 키 순서와 상관없이 같은 해시."""
    s = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def ingest_session(conn, *, guardian_user_id, payload):
    """검증 + 인가 + 원자적 저장. 결과: inserted / duplicate / conflict_payload_mismatch."""
    if not guardian_user_id:
        raise NotAuthorizedError("인증이 필요합니다")
    if len(json.dumps(payload, ensure_ascii=False).encode("utf-8")) > MAX_PAYLOAD_BYTES:
        raise ValidationFailed(["payload: 크기 초과"])
    errors = validate_session_payload(payload)
    if errors:
        raise ValidationFailed(errors)
    link = conn.execute(
        "select grade from eb_child_links where child_id=%s and guardian_user_id=%s and revoked_at is null",
        (payload["child_id"], guardian_user_id)).fetchone()
    if link is None:
        raise NotAuthorizedError("접근할 수 없습니다")
    with conn.transaction():                       # 함수 내부 실패는 전체 롤백
        row = conn.execute("select eb_ingest_game_session(%s::jsonb, %s::smallint, %s)",
                           (json.dumps(payload), link[0], canonical_sha256(payload))).fetchone()
    return row[0]
