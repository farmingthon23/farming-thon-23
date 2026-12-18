"""POST /api/v1/sessions 시험 (합성·익명 자료, 개발용 모의 인증)."""
from __future__ import annotations

import json
import os
import time

import jwt
import pytest

from app.config import build_cors_origins, load_settings
from app.store import SqliteStore, StoreError
from .conftest import CHILD, HEAD_A, HEAD_B, SID, build_client, clone, make_settings, normal_session, post

SAMPLES = os.environ.get("ANALYZER_SAMPLES", "")   # 익명 예시 폴더 (없으면 해당 시험은 건너뜀)


def sample(name):
    with open(os.path.join(SAMPLES, name), encoding="utf-8") as f:
        return json.load(f)


# ---------- 1. 정상 ----------
def test_normal_session_is_stored_and_analyzable(client, env):
    r = post(client, normal_session())
    assert r.status_code == 201
    b = r.json()
    assert b["ok"] and b["delivery"] == "complete"
    assert b["storage"]["stored"] and b["storage"]["durable"] and not b["storage"]["duplicate"]
    assert b["analysis"]["eligible"] and b["analysis"]["hold_reasons"] == []
    assert b["analysis"]["pipeline"] == "not_connected"      # 06~08 미연결을 숨기지 않는다
    assert b["verification"]["status"] == "match"
    assert b["progress_metrics"]["status"] == "ok"
    assert b["verification"]["server_level_result"]["passed"] is True
    assert env[1].state.store.count_sessions() == 1


def test_legacy_fields_optional_and_ignored(client):
    s = normal_session()
    assert post(client, s).status_code == 201                 # day_index 등이 없어도 된다
    s2 = normal_session(session_id="11111111-2222-4333-8444-555555555552", no_game=2, no_overall=2)
    s2.update({"day_index": 3, "event_id": "e1", "variant_id": "v1"})
    assert post(client, s2).status_code == 201                # 있어도 거부하지 않는다


def test_korean_text_kept_as_utf8(client, env):
    s = normal_session()
    s["trials"][2]["extra"]["memo"] = "반짝반짝 한글 메모"
    assert post(client, s).status_code == 201
    row = env[1].state.store.get_session(SID)
    assert "반짝반짝 한글 메모" in row["raw_json"]


# ---------- 서버 독립 검산 ----------
def test_server_recompute_detects_wrong_pass_and_keeps_raw(client, env):
    s = normal_session()
    s["level_result"]["passed"] = True
    for t in s["trials"]:                                     # 본 문항 6개를 오답으로 바꿔 정답률을 낮춘다
        if not t["is_practice"] and t["trial_no"] <= 8:
            t.update(is_correct_first=False, result="failed", wrong_count=1, error_type=["swap"])
    r = post(client, s)
    assert r.status_code == 201
    b = r.json()
    assert b["verification"]["status"] == "mismatch"
    assert b["verification"]["server_level_result"]["passed"] is False
    assert b["progress_metrics"]["status"] == "hold"
    assert "server_recompute_mismatch" in b["progress_metrics"]["hold_reasons"]
    saved = json.loads(env[1].state.store.get_session(SID)["raw_json"])
    assert saved["level_result"]["passed"] is True            # 원본은 고치지 않는다


# ---------- 2. 이탈·조기 종료 ----------
def test_abandoned_is_stored_but_analysis_held(client):
    s = normal_session()
    s["status"] = "abandoned"
    s["trials"] = s["trials"][:5]
    s["level_result"].update(passed=False, finished=False, first_try_acc=0.3, played_trials=3, next_level=3)
    s["summary"].update(n_trials=3, accuracy_rate=1.0, rt_median_ms=1200, max_load=3, top_error_type=None)
    b = post(client, s).json()
    assert b["delivery"] == "complete" and b["storage"]["stored"]
    assert b["analysis"]["eligible"] is False and "abandoned" in b["analysis"]["hold_reasons"]
    assert b["progress_metrics"]["status"] == "hold"


def test_stopped_early_is_kept_not_held(client):
    s = normal_session()
    s["stopped_early"] = True
    s["trials"] = s["trials"][:2] + [t for t in s["trials"] if not t["is_practice"]][:5]
    for t in s["trials"][-2:]:
        t.update(is_correct_first=False, result="failed", wrong_count=1, error_type=["swap"])
    s["level_result"].update(passed=False, finished=False, first_try_acc=0.3, played_trials=5, next_level=3)
    s["summary"].update(n_trials=5, accuracy_rate=0.6, rt_median_ms=1200, top_error_type="swap")
    b = post(client, s).json()
    assert b["storage"]["stored"]
    assert "stopped_early_kept" in b["flags"]
    assert "too_few_trials" not in b["analysis"]["hold_reasons"]


# ---------- 3. 중복·충돌 ----------
def test_same_session_same_content_returns_existing(client, env):
    s = normal_session()
    first = post(client, s)
    shuffled = json.loads(json.dumps(s, sort_keys=True))       # 키 순서만 다른 같은 내용
    second = post(client, shuffled)
    assert first.status_code == 201 and second.status_code == 200
    assert second.json()["storage"]["duplicate"] is True
    assert second.json()["storage"]["stored_at"] == first.json()["storage"]["stored_at"]
    assert env[1].state.store.count_sessions() == 1


def test_same_session_different_content_is_conflict_and_protected(client, env):
    s = normal_session()
    assert post(client, s).status_code == 201
    before = env[1].state.store.get_session(SID)["raw_json"]
    s2 = clone(s)
    s2["trials"][3]["rt_ms"] = 999
    r = post(client, s2)
    assert r.status_code == 409 and r.json()["error"]["code"] == "session_content_conflict"
    assert env[1].state.store.get_session(SID)["raw_json"] == before
    assert env[1].state.store.count_sessions() == 1


def test_other_user_resend_gets_no_existing_content(client, env):
    s = normal_session()
    assert post(client, s).status_code == 201
    # 연결 없는 사용자 → 403
    r = post(client, s, headers=HEAD_B)
    assert r.status_code == 403 and r.json()["error"]["code"] == "child_not_linked"
    # 같은 아이에 연결된 다른 보호자가 같은 session_id 를 보내도 기존 내용·결과는 돌려주지 않는다
    env[1].state.store.add_child_link("guardian-b", CHILD, 2)
    r = post(client, s, headers=HEAD_B)
    assert r.status_code == 409 and r.json()["error"]["code"] == "session_id_unavailable"
    text = r.text
    for leaked in ("verification", "analysis", "storage", "stored_at", "server_level_result"):
        assert leaked not in text
    assert env[1].state.store.count_sessions() == 1


# ---------- 4. 잘못된 구조 ----------
@pytest.mark.parametrize("mutate, path", [
    (lambda s: s.pop("trials"), "trials"),
    (lambda s: s.update(trials="x"), "trials"),
    (lambda s: s.update(grade=5), "grade"),
    (lambda s: s.update(grade=None), "grade"),
    (lambda s: s.update(grade=3), "grade"),                    # 연결된 학년(2)과 다름
    (lambda s: s.update(session_id="not-a-uuid"), "session_id"),
    (lambda s: s.update(game_id="nope"), "game_id"),
    (lambda s: s.update(domain="attention"), "domain"),         # seq_tap 의 영역이 아님
    (lambda s: s.update(level=11), "level"),
    (lambda s: s.update(status="error"), "status"),
    (lambda s: s.update(started_at="2026-12-18 15:00"), "started_at"),
    (lambda s: s.update(session_no_game=5, session_no_overall=1), "session_no_game"),
    (lambda s: s["trials"][3].update(trial_no=s["trials"][2]["trial_no"]), "trials[3].trial_no"),
    (lambda s: s["trials"][3].update(level=4), "trials[3].level"),
    (lambda s: s["trials"][3].update(wrong_count=True), "trials[3].wrong_count"),   # 불리언은 정수가 아니다
    (lambda s: s["trials"][3].update(result="great"), "trials[3].result"),
    (lambda s: s["trials"][3].update(hint_level_max=4), "trials[3].hint_level_max"),
    (lambda s: s["trials"][3].update(error_type="swap"), "trials[3].error_type"),
    (lambda s: s["trials"][3].update(rt_ms="빠름"), "trials[3].rt_ms"),
])
def test_invalid_structure_is_422_and_not_stored(client, env, mutate, path):
    s = normal_session()
    mutate(s)
    r = post(client, s)
    assert r.status_code == 422, r.text
    assert r.json()["error"]["code"] == "invalid_structure"
    assert path in [i["path"] for i in r.json()["error"]["issues"]]
    assert env[1].state.store.count_sessions() == 0


def test_bad_transport(client):
    assert post(client, None, raw=b"{not json").status_code == 400
    assert post(client, None, raw=b'{"a": NaN}').status_code == 400
    assert post(client, None, raw="{\"a\":\"가\"}".encode("cp949")).status_code == 400
    assert post(client, None, raw=b"[1,2]").status_code == 422
    assert post(client, normal_session(), ctype="text/plain").status_code == 415


def test_body_too_large(tmp_path):
    c, _ = build_client(make_settings(tmp_path, max_body_bytes=2000))
    assert post(c, normal_session()).status_code == 413


# ---------- 5. 가입·피드·금지 항목 ----------
def test_signup_and_feed_payloads_are_wrong_format(client, env):
    signup = {"nickname": "테스트", "regionCode": "11", "childId": CHILD, "childGrade": 2,
              "supportTags": ["a"], "consentSigned": True}
    feed = {"cards": [{"id": "c1", "type": "t", "title": "x", "summary": "y", "regionCode": "11",
                       "tags": [], "targetUrl": "https://example.org", "institutionName": "기관"}]}
    for body in (signup, feed):
        r = post(client, body)
        assert r.status_code == 422 and r.json()["error"]["code"] == "wrong_payload_type"
    assert env[1].state.store.count_sessions() == 0


@pytest.mark.parametrize("key, value", [
    ("supportTags", ["a"]), ("consentSigned", True), ("mode", "dev"),
    ("social_security_score", 3), ("nickname", "별명"), ("regionCode", "11"),
])
def test_forbidden_fields_rejected(client, env, key, value):
    s = normal_session()
    s[key] = value
    r = post(client, s)
    assert r.status_code == 422 and r.json()["error"]["code"] == "forbidden_field"
    assert env[1].state.store.count_sessions() == 0


def test_forbidden_nested_support_key(client):
    s = normal_session()
    s["trials"][2]["extra"]["support_tags"] = ["a"]
    assert post(client, s).json()["error"]["code"] == "forbidden_field"


# ---------- 6. 권한 ----------
def test_auth_required_and_child_link(client):
    s = normal_session()
    assert client.post("/api/v1/sessions", json=s).status_code == 401
    assert post(client, s, headers={"Authorization": "Bearer nonsense"}).status_code == 401
    other = normal_session(child="anon-test-777")              # 연결되지 않은 아이
    r = post(client, other)
    assert r.status_code == 403 and r.json()["error"]["code"] == "child_not_linked"


def test_jwt_mode(tmp_path):
    secret = "x" * 40                                           # 시험용 가짜 비밀키 (실제 키 아님)
    c, app = build_client(make_settings(tmp_path, auth_mode="jwt", jwt_secret=secret))
    app.state.store.add_child_link("uid-1", CHILD, 2)

    def tok(**kw):
        claims = {"sub": "uid-1", "aud": "authenticated", "exp": int(time.time()) + 600}
        claims.update(kw)
        return {"Authorization": "Bearer " + jwt.encode(claims, secret, algorithm="HS256")}

    assert post(c, normal_session(), headers=tok()).status_code == 201
    s2 = normal_session(session_id="11111111-2222-4333-8444-555555555559", no_game=2, no_overall=2)
    assert post(c, s2, headers=tok(exp=int(time.time()) - 5)).status_code == 401
    bad = {"Authorization": "Bearer " + jwt.encode({"sub": "uid-1", "aud": "authenticated", "exp": int(time.time()) + 600}, "y" * 40, algorithm="HS256")}
    assert post(c, s2, headers=bad).status_code == 401


def test_dev_auth_refused_in_prod():
    with pytest.raises(ValueError):
        load_settings({"APP_ENV": "prod", "AUTH_MODE": "dev"})


# ---------- 7. 늦은 순서 도착 ----------
def test_late_arrival_and_duplicate_number(client):
    s3 = normal_session(session_id="11111111-2222-4333-8444-5555555555a3", no_game=3, no_overall=3)
    s2 = normal_session(session_id="11111111-2222-4333-8444-5555555555a2", no_game=2, no_overall=2)
    s2b = normal_session(session_id="11111111-2222-4333-8444-5555555555b2", no_game=2, no_overall=2)
    assert post(client, s3).status_code == 201
    late = post(client, s2)
    assert late.status_code == 201 and "arrived_out_of_order" in late.json()["flags"]
    dup = post(client, s2b)                                      # 같은 실행 번호, 다른 session_id
    assert dup.status_code == 201
    assert "session_no_game_duplicate" in dup.json()["flags"]
    assert "session_no_duplicate" in dup.json()["progress_metrics"]["hold_reasons"]


# ---------- 저장 구분 ----------
def test_memory_store_is_not_real_storage():
    c, _ = build_client(make_settings(None))
    r = post(c, normal_session())
    b = r.json()
    assert r.status_code == 202 and b["delivery"] == "test_only"
    assert b["storage"]["durable"] is False and b["storage"]["backend"] == "sqlite_memory_test"


class _FailingStore(SqliteStore):
    def save_session(self, rec):
        raise StoreError("disk full")


def test_storage_failure_never_acknowledges(tmp_path):
    c, _ = build_client(make_settings(tmp_path), store=_FailingStore(str(tmp_path / "f.sqlite3")))
    r = post(c, normal_session())
    assert r.status_code == 503 and r.json()["error"]["code"] == "storage_unavailable"
    assert "delivery" not in r.json()


# ---------- 분석 연결부 ----------
def test_pipeline_result_stored_separately_and_not_returned(tmp_path):
    import types, sys
    mod = types.ModuleType("fake_pipeline")
    mod.run = lambda session: {"norm_version": "test-0", "z": -1.2, "level": "signal"}
    mod.boom = lambda session: 1 / 0
    sys.modules["fake_pipeline"] = mod
    c, app = build_client(make_settings(tmp_path, analysis_entrypoint="fake_pipeline:run"))
    b = post(c, normal_session()).json()
    assert b["analysis"]["pipeline"] == "ok" and "signal" not in json.dumps(b)    # 해석 결과는 화면으로 보내지 않는다
    row = app.state.store.get_session(SID)
    assert json.loads(row["analysis_json"])["z"] == -1.2 and row["analysis_version"] == "test-0"
    assert "z" not in json.loads(row["raw_json"])
    c2, app2 = build_client(make_settings(tmp_path, db_path=str(tmp_path / "b.sqlite3"),
                                         analysis_entrypoint="fake_pipeline:boom"))
    r = post(c2, normal_session())
    assert r.status_code == 201 and r.json()["analysis"]["pipeline"] == "error"    # 분석 오류가 저장을 막지 않는다


# ---------- health / CORS ----------
def test_health(client, env):
    r = client.get("/health")
    assert r.status_code == 200
    b = r.json()
    assert b["status"] == "ok" and b["storage"]["ok"] and b["analysis_pipeline_connected"] is False
    assert "secret" not in r.text.lower()


def test_health_degraded_when_storage_down(env):
    client, app = env
    app.state.store.ping = lambda: False
    assert client.get("/health").status_code == 503


@pytest.mark.parametrize("origin, allowed", [
    ("http://localhost:5500", True), ("http://127.0.0.1:5500", True),
    ("https://evil.example", False), ("http://localhost:3000", False),
])
def test_cors_origins(client, origin, allowed):
    r = client.options("/api/v1/sessions", headers={
        "Origin": origin, "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization,content-type"})
    got = r.headers.get("access-control-allow-origin")
    assert (got == origin) if allowed else (got is None)


def test_cors_deploy_origin_is_setting_only():
    assert "https://team.example.github.io" not in build_cors_origins(None, [])
    assert "https://team.example.github.io" in build_cors_origins("https://team.example.github.io/", [])
    with pytest.raises(ValueError):
        build_cors_origins("*", [])


# ---------- 익명 예시(로봇) 파일 ----------
@pytest.mark.skipif(not SAMPLES, reason="ANALYZER_SAMPLES 환경변수에 익명 예시 폴더를 지정하면 실행")
@pytest.mark.parametrize("name, grade", [
    ("seq_tap_completed.session.json", 2), ("seq_tap_abandoned.session.json", 2),
    ("rule_shift_with_switches.session.json", 3),
])
def test_robot_samples(client, name, grade):
    s = sample(name)
    r = post(client, s)                                          # 예시는 grade 가 null (데모 아이)
    assert r.status_code == 422 and "grade" in [i["path"] for i in r.json()["error"]["issues"]]
    s["grade"] = grade                                           # 로그인 학년을 넣으면 받는다
    r = post(client, s)
    assert r.status_code == 201, r.text
    b = r.json()
    # 게임이 낸 클리어 판정과 서버 재계산이 같아야 한다
    lr_mis = [m for m in b["verification"]["mismatches"] if m["scope"] == "level_result"]
    assert lr_mis == []
    if "abandoned" not in name:
        assert "early_touch_over_limit" in b["analysis"]["hold_reasons"]   # 로봇은 반응시간이 비현실적으로 빠르다


# ---------- 힌트를 쓰면 정답률이 높아도 클리어가 아니다 (서버 검산) ----------
def _hinted_session():
    s = normal_session()
    t = s["trials"][-1]                                          # 마지막 본 문항을 '힌트 후 정답'으로 바꾼다
    t.update(is_correct_first=False, result="correct_after_hint", wrong_count=0, hint_count=1,
             hint_level_max=1, error_type=[])
    s["level_result"].update(passed=False, hint_used=True, first_try_acc=0.9, next_level=3)
    s["summary"].update(accuracy_rate=0.9, hint_rate=0.1, top_error_type=None)
    return s


def test_hint_used_means_not_passed_honest_client(client):
    b = post(client, _hinted_session()).json()
    assert b["verification"]["status"] == "match"
    assert b["verification"]["server_level_result"]["passed"] is False
    assert b["verification"]["server_level_result"]["hint_used"] is True


def test_hint_used_but_client_claims_passed(client):
    s = _hinted_session()
    s["level_result"].update(passed=True, next_level=4)           # 게임이 잘못 보냈다고 가정
    b = post(client, s).json()
    fields = {(m["scope"], m["field"]) for m in b["verification"]["mismatches"]}
    assert ("level_result", "passed") in fields and ("level_result", "next_level") in fields
    assert b["progress_metrics"]["status"] == "hold"
