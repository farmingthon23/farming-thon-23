"""시험 공통 준비.

· DB 시험은 환경변수 TEST_DATABASE_URL 이 있을 때만 실행한다. 없으면 '미검증'으로 건너뛴다.
· 안전장치: 호스트가 localhost/127.0.0.1 이고 DB 이름이 eb_test 로 시작해야 한다 (운영 DB 보호).
· 시험 시작 때 eb_ 신규 테이블만 지우고 다시 만든다. 기존 테이블은 건드리지 않는다.
"""
import base64
import contextlib
import json
import os
import pathlib
import urllib.parse
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SQL = ROOT / "sql"
SAMPLES = pathlib.Path(os.environ.get("EDU_SAMPLES_DIR", ROOT / "analyzer_samples"))

A_USER = "11111111-1111-4111-8111-111111111111"   # 합성 보호자 A
B_USER = "22222222-2222-4222-8222-222222222222"   # 합성 보호자 B


def _db_url():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        return None
    u = urllib.parse.urlparse(url)
    name = (u.path or "/").lstrip("/")
    if u.hostname not in ("localhost", "127.0.0.1", "::1") or not name.startswith("eb_test"):
        pytest.exit("안전장치: TEST_DATABASE_URL 은 localhost 의 eb_test* DB 여야 합니다", returncode=2)
    return url


@pytest.fixture(scope="session")
def db_url():
    url = _db_url()
    if not url:
        pytest.skip("TEST_DATABASE_URL 없음 → DB 시험 미검증")
    return url


@pytest.fixture(scope="session", autouse=False)
def migrated(db_url):
    import psycopg
    with psycopg.connect(db_url, autocommit=True) as c:
        has_roles = c.execute("select count(*) from pg_roles where rolname in ('anon','authenticated','service_role')").fetchone()[0] == 3
        has_uid = c.execute("select to_regprocedure('auth.uid()') is not null").fetchone()[0]
        if not (has_roles and has_uid):      # 새로 만든 eb_test DB 에는 auth.uid() 가 없을 수 있다
            if os.environ.get("TEST_ALLOW_STUB") != "1":
                pytest.skip("Supabase 역할 없음. 임시 DB 라면 TEST_ALLOW_STUB=1 로 스텁 적용")
            c.execute((ROOT / "tests" / "supabase16" / "stub_supabase_roles.sql").read_text(encoding="utf-8"))
        for f in ("16_99_rollback.sql", "16_01_schema.sql", "16_02_ingest_fn.sql", "16_03_rls.sql"):
            c.execute((SQL / f).read_text(encoding="utf-8"))
    return True


@pytest.fixture
def conn(db_url, migrated):
    """슈퍼유저/서버 권한 연결 (RLS 우회). 시험마다 데이터를 비운다."""
    import psycopg
    with psycopg.connect(db_url, autocommit=True) as c:
        c.execute("truncate eb_child_support_scores, eb_analysis_results, eb_norm_table_versions, "
                  "eb_child_progress_holds, eb_session_conflicts, eb_game_trials, eb_game_sessions, "
                  "eb_child_links, eb_guardian_profiles restart identity cascade")
        yield c


@pytest.fixture
def new_conn(db_url):
    """동시성 시험용: 연결을 여러 개 만들어 준다."""
    import psycopg
    opened = []

    def make():
        c = psycopg.connect(db_url, autocommit=True)
        opened.append(c)
        return c
    yield make
    for c in opened:
        c.close()


@pytest.fixture
def as_role(db_url):
    """사용자 권한 연결: SET ROLE + JWT 클레임 설정. role: authenticated / anon / service_role."""
    import psycopg

    @contextlib.contextmanager
    def _ctx(role, user_id=None):
        with psycopg.connect(db_url, autocommit=True) as c:
            claims = {"role": role}
            if user_id:
                claims["sub"] = user_id
            c.execute("select set_config('request.jwt.claims', %s, false)", (json.dumps(claims),))
            c.execute(f"set role {role}")
            yield c
    return _ctx


@pytest.fixture
def make_ring():
    from edu_api16.score_crypto import KeyRing
    # 일회용 시험 키: 시험마다 새로 만들고 어디에도 출력·저장하지 않는다
    def _make(versions=("v1",), active=None):
        return KeyRing({v: os.urandom(32) for v in versions}, active or versions[-1])
    return _make


def load_sample(name):
    return json.loads((SAMPLES / f"{name}.session.json").read_text(encoding="utf-8"))


def seed_guardian(conn, user_id, child_id, grade, nickname="시험보호자"):
    conn.execute("insert into eb_guardian_profiles(guardian_user_id, nickname, region_code, consent_signed) "
                 "values (%s,%s,'seoul-gangnam',true) on conflict do nothing", (user_id, nickname))
    conn.execute("insert into eb_child_links(child_id, guardian_user_id, grade) values (%s,%s,%s)",
                 (child_id, user_id, grade))


def clone_with(payload, **over):
    p = json.loads(json.dumps(payload))
    p.update(over)
    return p


def new_uuid():
    return str(uuid.uuid4())
