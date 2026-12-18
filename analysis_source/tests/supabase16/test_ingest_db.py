"""한 판 저장: 키 구분·중복·동시 전송·충돌 추적·저장 중 장애 복구 (로컬 개발 DB, 합성 자료만)."""
import json
import threading

import pytest

from conftest import A_USER, B_USER, clone_with, load_sample, new_uuid, seed_guardian
from edu_api16.errors import NotAuthorizedError, ValidationFailed
from edu_api16.session_ingest import canonical_sha256, ingest_session

SAMPLES = ("seq_tap_completed", "seq_tap_abandoned", "rule_shift_with_switches")
CHILD_OF = {"seq_tap_completed": "anon-test-001", "seq_tap_abandoned": "anon-test-002",
            "rule_shift_with_switches": "anon-test-003"}


def count(conn, table, where="true", args=()):
    return conn.execute(f"select count(*) from {table} where {where}", args).fetchone()[0]


@pytest.fixture
def seeded(conn):
    for name, cid in CHILD_OF.items():
        seed_guardian(conn, A_USER, cid, grade=2) if name == SAMPLES[0] else conn.execute(
            "insert into eb_child_links(child_id, guardian_user_id, grade) values (%s,%s,2)", (cid, A_USER))
    return conn


@pytest.mark.parametrize("name", SAMPLES)
def test_samples_roundtrip(seeded, name):
    p = load_sample(name)
    r = ingest_session(seeded, guardian_user_id=A_USER, payload=p)
    assert r["result"] == "inserted"
    s = seeded.execute("select grade, grade_game_raw, status, status_raw, game_id, level, form_id, "
                       "session_no_overall, session_no_game, expected_trials, played_trials, passed, "
                       "motor_baseline_ms, summary, level_result from eb_game_sessions where session_id=%s",
                       (p["session_id"],)).fetchone()
    assert s[0] == 2 and s[1] is None                    # 게임 grade 는 null → 서버 연결 grade 로 채움, 원래 값 보존
    assert s[2] == s[3] == p["status"]                   # 원래 status 보존
    assert (s[4], s[5], s[6]) == (p["game_id"], p["level"], p["form_id"])
    assert (s[7], s[8]) == (p["session_no_overall"], p["session_no_game"])
    assert (s[9], s[10], s[11]) == (p["level_result"]["expected_trials"], p["level_result"]["played_trials"],
                                    p["level_result"]["passed"])
    assert s[12] == p["motor_baseline_ms"]
    assert s[13] == p["summary"] and s[14] == p["level_result"]     # 추가 지표·원본 복원 가능
    assert count(seeded, "eb_game_trials", "session_id=%s", (p["session_id"],)) == len(p["trials"])


def test_trials_restore_exactly(seeded):
    p = load_sample("rule_shift_with_switches")
    ingest_session(seeded, guardian_user_id=A_USER, payload=p)
    rows = seeded.execute("select trial_no, item_id, is_practice, result, error_type, extra "
                          "from eb_game_trials where session_id=%s order by trial_no", (p["session_id"],)).fetchall()
    assert [r[0] for r in rows] == [t["trial_no"] for t in p["trials"]]
    assert [r[5] for r in rows] == [t["extra"] for t in p["trials"]]
    assert [r[4] for r in rows] == [t["error_type"] for t in p["trials"]]
    assert any(r[2] for r in rows) and any(not r[2] for r in rows)     # 연습·본 문항 모두 보존


def test_kst_date_crosses_midnight(seeded):
    """15:48Z(12-18) 는 한국 시간으로 12-19 00:48 → 날짜는 한국 기준 12-19."""
    p = load_sample("seq_tap_completed")
    ingest_session(seeded, guardian_user_id=A_USER, payload=p)
    d, raw, off = seeded.execute("select started_date_kst::text, started_at_raw, started_tz_offset_min "
                                 "from eb_game_sessions where session_id=%s", (p["session_id"],)).fetchone()
    assert d == "2026-12-19" and raw == p["started_at"] and off == 0


def test_offset_timezone_kept(seeded):
    p = clone_with(load_sample("seq_tap_completed"), session_id=new_uuid(), started_at="2026-12-18T23:30:00.000+09:00")
    ingest_session(seeded, guardian_user_id=A_USER, payload=p)
    d, off = seeded.execute("select started_date_kst::text, started_tz_offset_min from eb_game_sessions "
                            "where session_id=%s", (p["session_id"],)).fetchone()
    assert d == "2026-12-18" and off == 540


def test_item_id_reuse_across_practice_and_main_is_ok_but_trial_no_is_the_key(seeded):
    p = clone_with(load_sample("seq_tap_completed"), session_id=new_uuid())
    p["trials"][2]["item_id"] = p["trials"][0]["item_id"]            # 연습·본 문항이 같은 item_id 를 써도 저장됨
    assert ingest_session(seeded, guardian_user_id=A_USER, payload=p)["result"] == "inserted"
    dup = clone_with(p, session_id=new_uuid())
    dup["trials"][3]["trial_no"] = dup["trials"][2]["trial_no"]       # 판 안에서 trial_no 중복은 거부
    with pytest.raises(ValidationFailed):
        ingest_session(seeded, guardian_user_id=A_USER, payload=dup)


def test_same_item_ids_in_different_sessions_do_not_collide(seeded):
    a = load_sample("seq_tap_completed")
    b = clone_with(a, session_id=new_uuid(), session_no_game=2, session_no_overall=2)
    ingest_session(seeded, guardian_user_id=A_USER, payload=a)
    ingest_session(seeded, guardian_user_id=A_USER, payload=b)
    assert count(seeded, "eb_game_trials", "item_id=%s", ("sq_B_L03_01",)) == 2


def test_duplicate_send_keeps_one(seeded):
    p = load_sample("seq_tap_completed")
    assert ingest_session(seeded, guardian_user_id=A_USER, payload=p)["result"] == "inserted"
    for _ in range(3):
        assert ingest_session(seeded, guardian_user_id=A_USER, payload=json.loads(json.dumps(p)))["result"] == "duplicate"
    assert count(seeded, "eb_game_sessions") == 1
    assert count(seeded, "eb_game_trials") == len(p["trials"])


def test_concurrent_duplicate_send_leaves_one(seeded, new_conn):
    p = load_sample("seq_tap_completed")
    results, errors = [], []
    barrier = threading.Barrier(8)

    def worker():
        c = new_conn()
        try:
            barrier.wait()
            results.append(ingest_session(c, guardian_user_id=A_USER, payload=p)["result"])
        except Exception as ex:                      # 시험 실패로 드러나도록 모은다
            errors.append(repr(ex))
    ts = [threading.Thread(target=worker) for _ in range(8)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert not errors, errors
    assert sorted(results) == ["duplicate"] * 7 + ["inserted"]
    assert count(seeded, "eb_game_sessions") == 1
    assert count(seeded, "eb_game_trials") == len(p["trials"])
    assert count(seeded, "eb_session_conflicts") == 0


def test_same_session_id_different_payload_is_tracked_not_overwritten(seeded):
    p = load_sample("seq_tap_completed")
    ingest_session(seeded, guardian_user_id=A_USER, payload=p)
    q = clone_with(p, duration_ms=1)
    assert ingest_session(seeded, guardian_user_id=A_USER, payload=q)["result"] == "conflict_payload_mismatch"
    assert seeded.execute("select duration_ms from eb_game_sessions where session_id=%s", (p["session_id"],)).fetchone()[0] == p["duration_ms"]
    assert count(seeded, "eb_session_conflicts", "kind='session_id_payload_mismatch'") == 1


def test_overlapping_run_numbers_hold_progress_without_deleting(seeded):
    a = load_sample("seq_tap_completed")
    b = clone_with(a, session_id=new_uuid(), started_at="2026-12-19T01:00:00.000Z")   # 같은 아동·게임·session_no_game=1
    ingest_session(seeded, guardian_user_id=A_USER, payload=a)
    r = ingest_session(seeded, guardian_user_id=A_USER, payload=b)
    assert r["result"] == "inserted" and r["progress_hold"] is True
    assert count(seeded, "eb_game_sessions") == 2                                  # 둘 다 남는다
    assert count(seeded, "eb_game_sessions", "progress_hold") == 2
    assert count(seeded, "eb_session_conflicts", "kind='dup_session_no_game'") == 1
    assert count(seeded, "eb_child_progress_holds", "child_id='anon-test-001' and game_id='seq_tap'") == 1
    assert count(seeded, "eb_game_trials") == len(a["trials"]) * 2


def test_overall_number_overlap_across_games_is_tracked(seeded):
    a = load_sample("seq_tap_completed")
    b = clone_with(a, session_id=new_uuid(), game_id="digit_back", session_no_game=1)   # 전체 번호만 겹침
    ingest_session(seeded, guardian_user_id=A_USER, payload=a)
    ingest_session(seeded, guardian_user_id=A_USER, payload=b)
    assert count(seeded, "eb_session_conflicts", "kind='dup_session_no_overall'") == 1
    assert count(seeded, "eb_child_progress_holds", "game_id='*'") == 1


def test_concurrent_overlapping_run_numbers_are_both_detected(seeded, new_conn):
    a = load_sample("seq_tap_completed")
    payloads = [clone_with(a, session_id=new_uuid()) for _ in range(6)]           # 번호가 모두 같은 서로 다른 판 6개
    barrier = threading.Barrier(6); errs = []

    def w(p):
        c = new_conn()
        try:
            barrier.wait(); ingest_session(c, guardian_user_id=A_USER, payload=p)
        except Exception as ex:
            errs.append(repr(ex))
    ts = [threading.Thread(target=w, args=(p,)) for p in payloads]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert not errs, errs
    assert count(seeded, "eb_game_sessions") == 6
    assert count(seeded, "eb_game_sessions", "progress_hold") == 6                 # 경쟁 상태로 누락된 판이 없음


def test_failure_mid_save_rolls_back_everything_then_recovers(seeded):
    """3번째 문항에서 DB 제약 위반 → 세션과 앞 문항까지 모두 되돌려져야 한다. 고친 뒤 재전송은 성공."""
    p = clone_with(load_sample("seq_tap_completed"), session_id=new_uuid(), session_no_game=7, session_no_overall=7)
    bad = json.loads(json.dumps(p))
    bad["trials"][2]["hint_level_max"] = 9                                          # 규격 밖 (0~3)
    with pytest.raises(Exception):
        seeded.execute("select eb_ingest_game_session(%s::jsonb, 2::smallint, %s)",
                       (json.dumps(bad), canonical_sha256(bad)))                    # 형식 검사를 우회해 DB 방어선 시험
    assert count(seeded, "eb_game_sessions", "session_id=%s", (p["session_id"],)) == 0
    assert count(seeded, "eb_game_trials", "session_id=%s", (p["session_id"],)) == 0
    assert ingest_session(seeded, guardian_user_id=A_USER, payload=p)["result"] == "inserted"   # 원상 복구 후 재전송
    assert count(seeded, "eb_game_trials", "session_id=%s", (p["session_id"],)) == len(p["trials"])


def test_service_layer_rejects_bad_shape_before_db(seeded):
    p = clone_with(load_sample("seq_tap_completed"), session_id=new_uuid())
    p["trials"][2]["hint_level_max"] = 9
    with pytest.raises(ValidationFailed):
        ingest_session(seeded, guardian_user_id=A_USER, payload=p)
    assert count(seeded, "eb_game_sessions") == 0
    with pytest.raises(ValidationFailed):
        ingest_session(seeded, guardian_user_id=A_USER, payload=clone_with(load_sample("seq_tap_completed"), domain="attention"))


def test_cross_guardian_and_unauthenticated_ingest_denied(seeded):
    seed_guardian(seeded, B_USER, "haneul01", grade=3)
    p = load_sample("seq_tap_completed")
    with pytest.raises(NotAuthorizedError):
        ingest_session(seeded, guardian_user_id=B_USER, payload=p)                  # B 가 A 의 자녀 판을 보냄
    with pytest.raises(NotAuthorizedError):
        ingest_session(seeded, guardian_user_id=None, payload=p)                    # 미인증
    assert count(seeded, "eb_game_sessions") == 0


def test_revoked_link_is_denied(seeded):
    seeded.execute("update eb_child_links set revoked_at = now() where child_id='anon-test-001'")
    with pytest.raises(NotAuthorizedError):
        ingest_session(seeded, guardian_user_id=A_USER, payload=load_sample("seq_tap_completed"))
