"""RLS·권한 시험. SET ROLE authenticated/anon + JWT 클레임으로 '사용자 권한'을 재현한다.
(로컬 Postgres 역할 전환 방식. 실제 Supabase PostgREST/JWT 경로는 별도 확인 필요 — 보고서 참조)
service_role 은 RLS 를 우회하므로 사용자 권한 통과 근거로 쓰지 않는다."""
import psycopg
import pytest

from conftest import A_USER, B_USER, load_sample, new_uuid, seed_guardian, clone_with
from edu_api16.session_ingest import ingest_session

DENIED = (psycopg.errors.InsufficientPrivilege,)
SAFE_COLS = "session_id, child_id, grade, game_id, level, status, passed, session_no_game, started_date_kst"


@pytest.fixture
def world(conn):
    """A: anon-test-001 / B: anon-test-002 — 각자 판 1개씩 (서버 경로로 저장)."""
    seed_guardian(conn, A_USER, "anon-test-001", 2)
    seed_guardian(conn, B_USER, "anon-test-002", 1, nickname="B보호자")
    ingest_session(conn, guardian_user_id=A_USER, payload=load_sample("seq_tap_completed"))
    ingest_session(conn, guardian_user_id=B_USER, payload=load_sample("seq_tap_abandoned"))
    conn.execute("insert into eb_analysis_results(session_id, analyzer_version, result) values (%s,'dev','{\"model_score\":0.42}')",
                 (load_sample("seq_tap_completed")["session_id"],))
    conn.execute("insert into eb_norm_table_versions(norm_version, game_id, grade, level, payload) values ('n0','seq_tap',2,3,'{}')")
    return conn


def test_a_sees_only_own_child_permitted_columns(world, as_role):
    with as_role("authenticated", A_USER) as c:
        rows = c.execute(f"select {SAFE_COLS} from eb_game_sessions").fetchall()
        assert [r[1] for r in rows] == ["anon-test-001"]                     # 정상 접근: 자기 자녀만
        assert [r[0] for r in c.execute("select child_id from eb_child_links").fetchall()] == ["anon-test-001"]


def test_cross_access_returns_nothing(world, as_role):
    with as_role("authenticated", B_USER) as c:
        assert c.execute("select count(*) from eb_game_sessions where child_id='anon-test-001'").fetchone()[0] == 0
        assert c.execute("select count(*) from eb_child_links where child_id='anon-test-001'").fetchone()[0] == 0
        assert c.execute("select count(*) from eb_guardian_profiles where guardian_user_id=%s", (A_USER,)).fetchone()[0] == 0


def test_unauthenticated_anon_denied_everywhere(world, as_role):
    with as_role("anon") as c:
        for t in ("eb_game_sessions", "eb_game_trials", "eb_child_links", "eb_guardian_profiles",
                  "eb_child_support_scores", "eb_analysis_results", "eb_norm_table_versions",
                  "eb_session_conflicts", "eb_child_progress_holds"):
            with pytest.raises(DENIED):
                c.execute(f"select * from {t}")


def test_authenticated_without_sub_sees_nothing(world, as_role):
    with as_role("authenticated", None) as c:            # 로그인 토큰은 있으나 sub 없음
        assert c.execute("select count(*) from eb_game_sessions").fetchone()[0] == 0


@pytest.mark.parametrize("col", ["level_result", "summary", "device", "field_origin", "payload_sha256",
                                 "progress_hold", "motor_baseline_ms", "grade_game_raw"])
def test_forbidden_session_columns_denied(world, as_role, col):
    with as_role("authenticated", A_USER) as c:
        with pytest.raises(DENIED):
            c.execute(f"select {col} from eb_game_sessions")
    with as_role("authenticated", A_USER) as c:
        with pytest.raises(DENIED):
            c.execute("select * from eb_game_sessions")        # select * 도 거부 (컬럼 권한 때문)


@pytest.mark.parametrize("t", ["eb_game_trials", "eb_analysis_results", "eb_norm_table_versions",
                               "eb_child_support_scores", "eb_session_conflicts", "eb_child_progress_holds"])
def test_server_only_tables_denied_for_guardian(world, as_role, t):
    """합성 정답열(trials.extra)·모델 점수·기준표·암호화 점수·충돌/보류는 공개 경로에서 제외."""
    with as_role("authenticated", A_USER) as c:
        with pytest.raises(DENIED):
            c.execute(f"select * from {t}")


def test_guardian_cannot_write(world, as_role):
    sid = load_sample("seq_tap_completed")["session_id"]
    with as_role("authenticated", A_USER) as c:
        for sql in ("insert into eb_game_sessions(session_id) values (gen_random_uuid())",
                    "update eb_game_sessions set passed = true",
                    "delete from eb_game_sessions",
                    "update eb_child_links set grade = 1",
                    "delete from eb_child_links",
                    "insert into eb_child_links(child_id, guardian_user_id, grade) values ('hack001', '%s', 1)" % A_USER):
            with pytest.raises(DENIED):
                c.execute(sql)
    assert world.execute("select count(*) from eb_game_sessions").fetchone()[0] == 2    # 변조 없음


def test_guardian_cannot_call_ingest_function(world, as_role):
    p = clone_with(load_sample("seq_tap_completed"), session_id=new_uuid(), session_no_game=9, session_no_overall=9)
    for role, uid in (("authenticated", A_USER), ("anon", None)):
        with as_role(role, uid) as c:
            with pytest.raises(DENIED):
                c.execute("select eb_ingest_game_session(%s::jsonb, 2::smallint, 'x')", ('{}',))


def test_revoked_link_hides_sessions(world, as_role):
    world.execute("update eb_child_links set revoked_at = now() where child_id='anon-test-001'")
    with as_role("authenticated", A_USER) as c:
        assert c.execute("select count(*) from eb_game_sessions").fetchone()[0] == 0


def test_service_role_reference_only(world, as_role):
    """참고용: 서버 권한은 모두 볼 수 있다. 이 결과를 '사용자 권한 통과'로 보고하지 않는다."""
    with as_role("service_role") as c:
        assert c.execute("select count(*) from eb_game_sessions").fetchone()[0] == 2
        assert c.execute("select count(*) from eb_game_trials").fetchone()[0] > 0
