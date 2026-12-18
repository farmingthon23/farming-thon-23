"""점수 저장/조회 분리 + 가입 요청 시험 (로컬 개발 DB, 합성 값만).
평문 점수 DB 부재·타인 조회·변조·잘못된 키·키 누락·실패 시 롤백을 확인한다."""
import os
from decimal import Decimal

import pytest

from conftest import A_USER, B_USER, seed_guardian
from edu_api16.errors import (DecryptionError, KeyUnavailableError, NotAuthorizedError,
                              ScoreNotAvailableError, ValidationFailed)
from edu_api16.score_crypto import KeyRing
from edu_api16.score_rules import ScoreResult
from edu_api16.score_store import read_score_internal, save_score
from edu_api16.signup import register_signup

SYN = Decimal("73.125")                       # 합성 점수 (실제 산식 결과 아님)
BODY = {"nickname": "하늘맘", "regionCode": "seoul-gangnam", "childId": "haneul01", "childGrade": 3,
        "supportTags": ["voucher", "care_gap"], "consentSigned": True}


class DevRule:
    """개발용 가상 산식 — 흐름 시험 전용. 실제 점수표·결합식이 아니다."""
    def compute(self, tags):
        return ScoreResult("computed", SYN, "dev-fake-0")


def count(conn, t, w="true", a=()):
    return conn.execute(f"select count(*) from {t} where {w}", a).fetchone()[0]


def dump_all_eb_text(conn):
    """eb_ 신규 테이블 전체 내용을 문자열로 모아 평문 부재를 검사한다."""
    tabs = [r[0] for r in conn.execute("select tablename from pg_tables where tablename like 'eb\\_%'")]
    return "\n".join(conn.execute(f'select coalesce(string_agg(t::text, E\'\\n\'), \'\') from "{t}" t').fetchone()[0]
                     for t in tabs)


@pytest.fixture
def linked(conn):
    seed_guardian(conn, A_USER, "haneul01", 3)
    seed_guardian(conn, B_USER, "other01", 1, nickname="B보호자")
    return conn


def test_save_then_read_matches_and_no_plaintext_in_db(linked, make_ring):
    ring = make_ring()
    save_score(linked, ring, guardian_user_id=A_USER, child_id="haneul01", result=DevRule().compute(()))
    assert read_score_internal(linked, ring, requester_user_id=A_USER, child_id="haneul01") == SYN
    row = linked.execute("select status, key_version, rule_version from eb_child_support_scores").fetchone()
    assert row == ("computed", "v1", "dev-fake-0")                         # 키 버전·규칙 버전·산출 상태 함께 관리
    dump = dump_all_eb_text(linked)
    assert "73.125" not in dump and "73,125" not in dump                   # DB 어디에도 평문 점수 없음


def test_other_guardian_cannot_read(linked, make_ring):
    ring = make_ring()
    save_score(linked, ring, guardian_user_id=A_USER, child_id="haneul01", result=DevRule().compute(()))
    with pytest.raises(NotAuthorizedError):
        read_score_internal(linked, ring, requester_user_id=B_USER, child_id="haneul01")
    with pytest.raises(NotAuthorizedError):
        read_score_internal(linked, ring, requester_user_id=None, child_id="haneul01")
    with pytest.raises(NotAuthorizedError):
        read_score_internal(linked, ring, requester_user_id=A_USER, child_id="nobody99")   # 없는 아동도 같은 응답


def test_db_tampering_is_rejected(linked, make_ring):
    ring = make_ring()
    save_score(linked, ring, guardian_user_id=A_USER, child_id="haneul01", result=DevRule().compute(()))
    linked.execute("update eb_child_support_scores set score_ct = set_byte(score_ct, 0, get_byte(score_ct, 0) # 1)")
    with pytest.raises(DecryptionError):
        read_score_internal(linked, ring, requester_user_id=A_USER, child_id="haneul01")


def test_db_rule_version_swap_is_rejected(linked, make_ring):
    ring = make_ring()
    save_score(linked, ring, guardian_user_id=A_USER, child_id="haneul01", result=DevRule().compute(()))
    linked.execute("update eb_child_support_scores set rule_version = 'dev-fake-1'")
    with pytest.raises(DecryptionError):
        read_score_internal(linked, ring, requester_user_id=A_USER, child_id="haneul01")


def test_ciphertext_moved_to_other_child_is_rejected(linked, make_ring):
    ring = make_ring()
    save_score(linked, ring, guardian_user_id=A_USER, child_id="haneul01", result=DevRule().compute(()))
    save_score(linked, ring, guardian_user_id=B_USER, child_id="other01",
               result=ScoreResult("computed", Decimal("1.5"), "dev-fake-0"))
    linked.execute("update eb_child_support_scores set score_ct=(select score_ct from eb_child_support_scores where child_id='haneul01'), "
                   "score_nonce=(select score_nonce from eb_child_support_scores where child_id='haneul01') where child_id='other01'")
    with pytest.raises(DecryptionError):
        read_score_internal(linked, ring, requester_user_id=B_USER, child_id="other01")


def test_wrong_key_and_missing_key_rejected(linked, make_ring):
    ring = make_ring()
    save_score(linked, ring, guardian_user_id=A_USER, child_id="haneul01", result=DevRule().compute(()))
    with pytest.raises(DecryptionError):
        read_score_internal(linked, make_ring(), requester_user_id=A_USER, child_id="haneul01")   # 다른 키(같은 v1)
    with pytest.raises(KeyUnavailableError):
        read_score_internal(linked, make_ring(("v9",)), requester_user_id=A_USER, child_id="haneul01")  # v1 키 없음
    with pytest.raises(KeyUnavailableError):
        KeyRing.from_env({})                                                                       # 키 환경변수 누락


def test_missing_key_on_save_stores_nothing(linked, make_ring):
    class NoKeyRing(KeyRing):
        def get(self, version):
            raise KeyUnavailableError("키 없음")
    ring = NoKeyRing({"v1": os.urandom(32)}, "v1")
    with pytest.raises(KeyUnavailableError):
        save_score(linked, ring, guardian_user_id=A_USER, child_id="haneul01", result=DevRule().compute(()))
    assert count(linked, "eb_child_support_scores") == 0                   # 평문 저장·0점 대체 없음


def test_pending_rule_stores_status_only_not_zero(linked, make_ring):
    save_score(linked, make_ring(), guardian_user_id=A_USER, child_id="haneul01", result=ScoreResult("pending_rule"))
    assert linked.execute("select status, score_ct, score_nonce, key_version from eb_child_support_scores").fetchone() == ("pending_rule", None, None, None)
    with pytest.raises(ScoreNotAvailableError) as ei:
        read_score_internal(linked, make_ring(), requester_user_id=A_USER, child_id="haneul01")
    assert ei.value.status == "pending_rule"


def test_db_constraint_blocks_plain_or_zero_substitution(linked):
    """우회 삽입도 막는다: computed 인데 암호문 없음 / 미산출인데 암호문 있음."""
    import psycopg
    with pytest.raises(psycopg.errors.CheckViolation):
        linked.execute("insert into eb_child_support_scores(child_id, guardian_user_id, status) values ('haneul01', %s, 'computed')", (A_USER,))
    with pytest.raises(psycopg.errors.CheckViolation):
        linked.execute("insert into eb_child_support_scores(child_id, guardian_user_id, status, score_ct, score_nonce) "
                       "values ('haneul01', %s, 'pending_rule', '\\x00', '\\x00')", (A_USER,))


def test_key_rotation_new_writes_use_new_version(linked, make_ring):
    old = make_ring(("v1",))
    save_score(linked, old, guardian_user_id=A_USER, child_id="haneul01", result=DevRule().compute(()))
    both = KeyRing({"v1": old.get("v1"), "v2": os.urandom(32)}, "v2")
    assert read_score_internal(linked, both, requester_user_id=A_USER, child_id="haneul01") == SYN
    save_score(linked, both, guardian_user_id=A_USER, child_id="haneul01", result=DevRule().compute(()))
    assert linked.execute("select key_version from eb_child_support_scores").fetchone()[0] == "v2"


# ------------------------- 가입 요청 -------------------------
def test_signup_pending_rule_flow(conn, make_ring):
    out = register_signup(conn, make_ring(), guardian_user_id=A_USER, body=BODY)
    assert out == {"registered": True, "childId": "haneul01"}               # 응답에 점수·태그 없음
    assert conn.execute("select nickname, region_code, consent_signed, shortform_opt_in from eb_guardian_profiles").fetchone() == ("하늘맘", "seoul-gangnam", True, False)
    assert conn.execute("select child_id, grade from eb_child_links").fetchone() == ("haneul01", 3)
    assert conn.execute("select status from eb_child_support_scores").fetchone()[0] == "pending_rule"
    dump = dump_all_eb_text(conn)
    assert "voucher" not in dump and "care_gap" not in dump                 # 원본 태그를 평문 저장하지 않음


def test_signup_with_dev_rule_encrypts(conn, make_ring):
    ring = make_ring()
    register_signup(conn, ring, guardian_user_id=A_USER, body=BODY, rule=DevRule())
    assert read_score_internal(conn, ring, requester_user_id=A_USER, child_id="haneul01") == SYN
    assert "73.125" not in dump_all_eb_text(conn)


@pytest.mark.parametrize("patch", [{"consentSigned": False}, {"childGrade": 4}, {"childGrade": "3"},
                                   {"supportTags": ["Voucher!"]}, {"supportTags": ["a", "a"]},
                                   {"regionCode": "서울"}, {"nickname": ""}, {"iq": 70}, {"diagnosis": "x"}])
def test_signup_rejects_bad_input_and_stores_nothing(conn, make_ring, patch):
    with pytest.raises(ValidationFailed):
        register_signup(conn, make_ring(), guardian_user_id=A_USER, body={**BODY, **patch})
    assert count(conn, "eb_guardian_profiles") == count(conn, "eb_child_links") == count(conn, "eb_child_support_scores") == 0


def test_signup_missing_field_rejected(conn, make_ring):
    b = dict(BODY); b.pop("childId")
    with pytest.raises(ValidationFailed):
        register_signup(conn, make_ring(), guardian_user_id=A_USER, body=b)


def test_signup_unauthenticated_and_cross_guardian(conn, make_ring):
    with pytest.raises(NotAuthorizedError):
        register_signup(conn, make_ring(), guardian_user_id=None, body=BODY)
    register_signup(conn, make_ring(), guardian_user_id=A_USER, body=BODY)
    with pytest.raises(NotAuthorizedError):                                  # B 가 A 의 childId 로 가입 시도
        register_signup(conn, make_ring(), guardian_user_id=B_USER, body={**BODY, "nickname": "B"})
    assert conn.execute("select guardian_user_id::text from eb_child_links").fetchone()[0] == A_USER
    assert count(conn, "eb_guardian_profiles", "guardian_user_id=%s", (B_USER,)) == 0      # B 프로필도 롤백


def test_signup_key_failure_rolls_back_everything(conn):
    class NoKeyRing(KeyRing):
        def get(self, version):
            raise KeyUnavailableError("키 없음")
    with pytest.raises(KeyUnavailableError):
        register_signup(conn, NoKeyRing({"v1": os.urandom(32)}, "v1"), guardian_user_id=A_USER, body=BODY, rule=DevRule())
    assert count(conn, "eb_guardian_profiles") == count(conn, "eb_child_links") == count(conn, "eb_child_support_scores") == 0


def test_signup_grade_ties_to_game_grade(conn, make_ring):
    """가입의 childGrade 가 게임 세션의 grade 로 이어진다 (게임이 grade=null 로 보내도)."""
    import json
    from conftest import clone_with, load_sample
    from edu_api16.session_ingest import ingest_session
    register_signup(conn, make_ring(), guardian_user_id=A_USER, body={**BODY, "childId": "anon-test-001"})
    p = load_sample("seq_tap_completed")
    ingest_session(conn, guardian_user_id=A_USER, payload=p)
    assert conn.execute("select grade, child_id from eb_game_sessions").fetchone() == (3, "anon-test-001")
