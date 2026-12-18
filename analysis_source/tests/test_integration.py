"""통합 시험: 가입(15) → 한 판 전송(14) → step03 분석 연결 → 점수 암호화 저장(16). 합성·익명 자료만 사용."""
from __future__ import annotations

import base64
import json
import os
import pathlib
import sqlite3

import pytest
from fastapi.testclient import TestClient

from analysis03.adapter import ENTRYPOINT
from app.config import DEFAULT_ANALYSIS_ENTRYPOINT, load_settings
from app.guardian import SIGNUP_PATH, build_signup_service
from app.main import create_app
from edu_api16.score_crypto import KeyRing, decrypt_score, EncryptedScore
from guardian_signup.ports import ScoreResult

from .conftest import HEAD_A, HEAD_B, SID, make_settings, normal_session, post

SIGNUP = {"nickname": "하늘맘", "regionCode": "seoul-gangnam", "childId": "haneul01",
          "childGrade": 2, "supportTags": ["voucher", "care_gap"], "consentSigned": True}
SAMPLES = pathlib.Path(__file__).resolve().parents[1] / "analyzer_samples"


def signup(client, body=SIGNUP, headers=HEAD_A):
    return client.post(SIGNUP_PATH, json=body, headers=headers)


@pytest.fixture
def app_client(tmp_path):
    app = create_app(make_settings(tmp_path, analysis_entrypoint=ENTRYPOINT))
    return TestClient(app), app


def test_default_entrypoint_is_step03(monkeypatch):
    monkeypatch.delenv("ANALYSIS_ENTRYPOINT", raising=False)
    assert load_settings({"APP_ENV": "dev"}).analysis_entrypoint == DEFAULT_ANALYSIS_ENTRYPOINT == ENTRYPOINT
    assert load_settings({"APP_ENV": "dev", "ANALYSIS_ENTRYPOINT": "off"}).analysis_entrypoint is None


def test_signup_then_session_end_to_end(app_client):
    c, app = app_client
    r = signup(c)
    assert r.status_code == 200 and r.json() == {"status": "linked"}
    # 같은 요청을 다시 보내면 이미 연결됨
    assert signup(c).json() == {"status": "already_linked"}
    # 가입으로 만든 연결로 한 판 전송 (grade 2 = 가입 학년)
    s = normal_session(child="haneul01", grade=2)
    r = post(c, s)
    assert r.status_code == 201, r.text
    b = r.json()
    assert b["delivery"] == "complete" and b["analysis"]["pipeline"] == "ok"   # step03 분석이 실제로 돌았다
    assert "quality" not in json.dumps(b) and "z" not in b["analysis"]          # 해석 결과는 응답에 없음
    row = app.state.store.get_session(SID)
    ana = json.loads(row["analysis_json"])
    assert ana["norm_version"].startswith("step03/") and ana["input_valid"] is True
    assert ana["quality"]["session_id"] == SID
    assert row["analysis_version"] == ana["norm_version"]


def test_session_for_unregistered_child_is_rejected(app_client):
    c, _ = app_client
    assert post(c, normal_session(child="nobody01", grade=2)).status_code == 403


def test_session_grade_must_match_signup(app_client):
    c, _ = app_client
    signup(c)
    assert post(c, normal_session(child="haneul01", grade=3)).status_code == 422


def test_other_guardian_cannot_claim_child(app_client):
    c, app = app_client
    assert signup(c).status_code == 200
    r = signup(c, headers=HEAD_B)
    assert r.status_code == 403 and r.json() == {"error": "child_not_allowed", "field": "childId"}
    assert app.state.store.get_child_link("guardian-b", "haneul01") is None
    # 보호자 B 는 A 의 자녀 기록을 보낼 수 없다
    assert post(c, normal_session(child="haneul01", grade=2), headers=HEAD_B).status_code == 403


def test_signup_requires_login_and_consent(app_client):
    c, app = app_client
    assert c.post(SIGNUP_PATH, json=SIGNUP).status_code == 401
    assert signup(c, {**SIGNUP, "consentSigned": False}).status_code == 422
    assert app.state.store.get_child_link("guardian-a", "haneul01") is None


def test_grade_conflict_keeps_original_grade(app_client):
    c, app = app_client
    signup(c)
    assert signup(c, {**SIGNUP, "childGrade": 3}).json() == {"status": "already_linked"}
    link = app.state.store.get_child_link("guardian-a", "haneul01")
    assert link["grade"] == 2          # 원본 학년은 덮어쓰지 않는다
    with sqlite3.connect(app.state.store.path) as db:
        assert db.execute("select grade_conflict from child_links where child_id='haneul01'").fetchone()[0] == 1


def test_default_signup_stores_no_score_and_no_tags(app_client):
    c, app = app_client
    signup(c)
    with sqlite3.connect(app.state.store.path) as db:
        row = db.execute("select status, score_ct, score_nonce, input_state from child_support_scores").fetchone()
        dump = "\n".join(db.iterdump())
    assert row == ("pending_rule", None, None, "selected")       # 산식 전: 미산출, 0점 대체 없음
    assert "voucher" not in dump and "care_gap" not in dump       # 지원 항목 원본은 저장하지 않는다
    assert "하늘맘" in dump                                       # 프로필(별명)은 저장


def _app_with(tmp_path, calc, ring_loader):
    """점수 산식·키 공급자를 바꿔 끼운 앱 (24번 산식 연결 방법과 같다)."""
    from app.store import SqliteStore
    settings = make_settings(tmp_path)
    store = SqliteStore(settings.db_path)
    app = create_app(settings, store=store, signup_service=build_signup_service(store, calc, ring_loader))
    return TestClient(app), app


def test_score_is_encrypted_when_rule_computes(tmp_path):
    ring = KeyRing({"v1": os.urandom(32)}, "v1")

    class Calc:
        def compute(self, data):
            return ScoreResult("computed", 0.4321)

    c, app = _app_with(tmp_path, Calc(), lambda: ring)
    assert signup(c).status_code == 200
    with sqlite3.connect(app.state.store.path) as db:
        status, ct, nonce, ver, rule = db.execute(
            "select status, score_ct, score_nonce, key_version, rule_version from child_support_scores").fetchone()
        dump = "\n".join(db.iterdump())
    assert status == "computed" and ct and nonce and ver == "v1"
    assert "0.4321" not in dump                                   # 평문 점수는 DB 에 없다
    plain = decrypt_score(ring, EncryptedScore(ct, nonce, ver), child_id="haneul01",
                          guardian_user_id="guardian-a", rule_version=rule)
    assert str(plain) == "0.4321"


def test_missing_key_cancels_whole_signup(tmp_path):
    from edu_api16.errors import KeyUnavailableError

    class Calc:
        def compute(self, data):
            return ScoreResult("computed", 0.5)

    def no_key():
        raise KeyUnavailableError("키 없음")

    c, app = _app_with(tmp_path, Calc(), no_key)
    r = signup(c)
    assert r.status_code == 503 and r.json()["error"]["code"] == "score_key_unavailable"
    # 연결·프로필·점수가 하나도 남지 않는다 (한 트랜잭션)
    assert app.state.store.get_child_link("guardian-a", "haneul01") is None
    with sqlite3.connect(app.state.store.path) as db:
        assert db.execute("select count(*) from guardian_profiles").fetchone()[0] == 0
        assert db.execute("select count(*) from child_support_scores").fetchone()[0] == 0


@pytest.mark.parametrize("name,child,grade", [("seq_tap_completed", "anon-test-001", 2), ("seq_tap_abandoned", "anon-test-001", 2),
                                                ("rule_shift_with_switches", "anon-test-001", 2)])
def test_real_game_samples_flow_through_step03(app_client, name, child, grade):
    c, app = app_client
    s = json.loads((SAMPLES / f"{name}.session.json").read_text(encoding="utf-8"))
    app.state.store.add_child_link("guardian-a", s["child_id"], grade)
    s["grade"] = grade
    r = post(c, s)
    assert r.status_code == 201, r.text
    b = r.json()
    row = app.state.store.get_session(s["session_id"])
    if b["analysis"]["eligible"]:
        assert b["analysis"]["pipeline"] == "ok" and json.loads(row["analysis_json"])["quality"]
    else:
        assert b["analysis"]["pipeline"] == "skipped_held"
