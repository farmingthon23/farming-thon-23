"""POST /api/v1/sessions : 게임 한 판(trials 전체 포함)을 한 번에 받는다.

처리 순서
 1) 로그인 확인(401) → 2) 본문 읽기·UTF-8·JSON(400/413/415)
 3) 가입 요청·피드 응답이 들어왔는지(422 wrong_payload_type)
 4) 금지 키(가입·지원·점수·개인정보) 검사(422)
 5) 로그인 주체와 child_id 연결 확인(403)
 6) 구조 검사(422) → 7) 서버 독립 검산·품질 표시 → 8) 분석 연결부 호출
 9) 저장(중복·충돌 처리) → 10) 저장이 끝난 뒤에만 전송 완료 응답
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, Optional

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from .. import quality, validation, verify
from ..analysis_hooks import run_pipeline
from ..auth import Principal, authenticate
from ..errors import ApiError
from ..store import StoreError, now_iso

router = APIRouter()


def _canonical_hash(body: Dict[str, Any]) -> str:
    """키 순서·공백이 달라도 내용이 같으면 같은 해시가 되게 한다."""
    text = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


async def _read_body(request: Request, limit: int) -> bytes:
    """본문을 읽되 limit 를 넘으면 중단한다 (413)."""
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > limit:
        raise ApiError(413, "payload_too_large", "한 판 데이터가 너무 큽니다")
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise ApiError(413, "payload_too_large", "한 판 데이터가 너무 큽니다")
        chunks.append(chunk)
    return b"".join(chunks)


def _parse_json(raw: bytes) -> Any:
    try:
        text = raw.decode("utf-8-sig")        # BOM 이 붙어 와도 UTF-8 로 받는다
    except UnicodeDecodeError:
        raise ApiError(400, "invalid_utf8", "본문이 UTF-8 이 아닙니다")

    def _no_const(name: str):
        raise ValueError(name)

    try:
        return json.loads(text, parse_constant=_no_const)   # NaN·Infinity 거부
    except (ValueError, RecursionError):
        raise ApiError(400, "invalid_json", "JSON 형식이 올바르지 않습니다")


def _response(status: int, body: Dict[str, Any]) -> JSONResponse:
    return JSONResponse(body, status_code=status)


def _delivery_view(stored: Dict[str, Any], durable: bool, backend: str, duplicate: bool) -> Dict[str, Any]:
    return {
        "stored": True,                      # 저장 트랜잭션이 끝났다
        "durable": durable,                  # 디스크에 남는 저장소인가 (메모리 시험 저장소는 False)
        "backend": backend,
        "duplicate": duplicate,              # 이미 저장돼 있던 같은 내용의 재전송인가
        "stored_at": stored["received_at"],
    }


def process_session(app_state, principal: Principal, raw: bytes, content_type: str) -> JSONResponse:
    settings = app_state.settings
    store = app_state.store

    if "json" not in content_type.lower():
        raise ApiError(415, "unsupported_media_type", "Content-Type 은 application/json 이어야 합니다")
    body = _parse_json(raw)
    if not isinstance(body, dict):
        raise ApiError(422, "invalid_structure", "한 판 객체(JSON object)여야 합니다",
                       [{"path": "", "code": "type", "message": "객체가 아닙니다"}])

    kind = validation.detect_wrong_payload(body)
    if kind:
        label = "보호자 가입 요청" if kind == "signup_request" else "피드 응답"
        raise ApiError(422, "wrong_payload_type",
                       f"{label} 형식입니다. 게임 한 판은 POST /api/v1/sessions 에 게임 기록 형식으로 보내 주세요")
    bad = validation.find_forbidden_keys(body)
    if bad:
        raise ApiError(422, "forbidden_field", "게임 기록에 넣을 수 없는 항목이 있습니다 (가입·지원·점수·개인정보)",
                       [{"path": p, "code": "forbidden", "message": "이 항목은 게임 기록에 붙일 수 없습니다"} for p in bad[:20]])

    # 로그인 주체와 child_id 연결 확인 (학년 매핑도 여기서 가져온다)
    child_id = body.get("child_id")
    if not isinstance(child_id, str) or not child_id:
        raise ApiError(422, "invalid_structure", "child_id 가 필요합니다",
                       [{"path": "child_id", "code": "required", "message": "필수 항목이 없습니다"}])
    link = store.get_child_link(principal.user_id, child_id)
    if link is None:
        raise ApiError(403, "child_not_linked", "이 로그인 정보로는 해당 아이의 기록을 보낼 수 없습니다")

    issues = validation.validate_session(body, link.get("grade"), settings.max_trials)
    if issues:
        raise ApiError(422, "invalid_structure", "한 판 데이터 구조가 올바르지 않습니다", issues)

    session_id = body["session_id"]
    chash = _canonical_hash(body)

    # 이미 저장된 세션이면 분석을 다시 돌리지 않고 기존 결과를 돌려준다 (사용자·내용 확인은 save 에서 한 번 더)
    # 새 세션이면 검산·품질 표시·분석을 계산한다.
    started = validation.parse_started_at(body["started_at"])
    num = store.numbering_info(child_id, body["game_id"], body["session_no_game"], session_id)
    server = verify.recompute(body, settings.quality)
    verification = verify.compare(body, server)
    qa = quality.assess(body, settings.quality, verification, num["duplicate_number"])
    analysis_run = run_pipeline(app_state.pipeline, body, qa["analysis"]["eligible"])

    flags = list(qa["notes"])
    if num["out_of_order"]:
        flags.append("arrived_out_of_order")      # 더 큰 실행 번호가 먼저 도착해 있었다 (정상 저장)
    if num["duplicate_number"]:
        flags.append("session_no_game_duplicate")

    received_at = now_iso()
    result_view = {
        "analysis": {
            "status": qa["analysis"]["status"],
            "eligible": qa["analysis"]["eligible"],
            "hold_reasons": qa["analysis"]["hold_reasons"],
            "pipeline": analysis_run["pipeline"],           # 해석 결과 자체는 돌려주지 않는다
        },
        "progress_metrics": qa["progress_metrics"],
        "verification": {
            "status": verification["status"],
            "mismatches": [{"scope": m["scope"], "field": m["field"]} for m in verification["mismatches"]],
            "server_level_result": verification["server_level_result"],
        },
        "flags": flags,
    }
    server_checks = {"verification": verification, "quality": qa, "flags": flags,
                     "numbering": num, "thresholds_note": "config.QualityThresholds 기준"}
    rec = {
        "session_id": session_id, "owner_user_id": principal.user_id, "child_id": child_id,
        "grade": body["grade"], "game_id": body["game_id"], "domain": body["domain"], "level": body["level"],
        "form_id": body["form_id"], "session_no_overall": body["session_no_overall"],
        "session_no_game": body["session_no_game"], "started_at": body["started_at"],
        "started_date_kst": validation.kst_date(started), "status": body["status"],
        "stopped_early": 1 if body.get("stopped_early") is True else 0,
        "schema_version": body["schema_version"], "content_hash": chash,
        "raw_json": raw.decode("utf-8-sig"),
        "server_checks_json": json.dumps(server_checks, ensure_ascii=False),
        "analysis_json": json.dumps(analysis_run["result"], ensure_ascii=False) if analysis_run["result"] is not None else None,
        "analysis_version": analysis_run["version"],
        "result_json": json.dumps(result_view, ensure_ascii=False),
        "received_at": received_at, "out_of_order": 1 if num["out_of_order"] else 0,
    }
    try:
        saved = store.save_session(rec)
    except StoreError:
        # 저장이 끝나지 않았으므로 전송 완료로 보이면 안 된다 (게임 쪽 Outbox 가 다시 보낸다)
        raise ApiError(503, "storage_unavailable", "저장하지 못했습니다. 잠시 뒤 다시 보내 주세요")

    outcome = saved["outcome"]
    if outcome == "owner_mismatch":
        raise ApiError(409, "session_id_unavailable", "이 세션 번호는 사용할 수 없습니다")
    if outcome == "content_conflict":
        raise ApiError(409, "session_content_conflict",
                       "같은 session_id 로 이미 다른 내용이 저장돼 있어 새 내용은 저장하지 않았습니다")

    durable, backend = settings.storage_durable, settings.storage_backend
    if outcome == "duplicate":
        row = saved["row"]
        view = json.loads(row["result_json"])
        stored_view = _delivery_view(row, durable, backend, True)
    else:
        view = result_view
        stored_view = _delivery_view(rec, durable, backend, False)

    # 전송 완료(delivery=complete)는 디스크 저장이 끝났을 때만 준다. 메모리 시험 저장소는 test_only.
    delivery = "complete" if durable else "test_only"
    status = (200 if outcome == "duplicate" else 201) if durable else 202
    return _response(status, {
        "ok": True, "session_id": session_id, "delivery": delivery,
        "storage": stored_view, **view,
    })


@router.post("/api/v1/sessions")
async def post_session(request: Request):
    state = request.app.state
    principal = authenticate(request, state.settings)
    raw = await _read_body(request, state.settings.max_body_bytes)
    return await run_in_threadpool(process_session, state, principal, raw, request.headers.get("content-type") or "")
