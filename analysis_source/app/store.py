"""저장소 (SQLite).

- 파일 경로를 주면 디스크에 남는 개발용 DB, ":memory:" 이면 시험용 저장소다.
  응답의 storage.durable 로 둘을 구분한다. 팀의 운영 DB(Supabase/Postgres)용 어댑터는
  아직 없다. SessionStore 와 같은 메서드를 가진 클래스를 추가하면 교체할 수 있다.
- 같은 session_id 는 한 번만 저장한다. (내용 같음 → 기존 결과, 내용 다름 → 충돌, 사용자 다름 → 거부)
- 원본 JSON(raw_json)과 서버 검산·분석 결과는 서로 다른 칸에 저장한다.
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Optional

SCHEMA = """
CREATE TABLE IF NOT EXISTS child_links (
    user_id        TEXT NOT NULL,
    child_id       TEXT NOT NULL,
    grade          INTEGER,
    grade_conflict INTEGER NOT NULL DEFAULT 0,   -- 가입 재요청의 학년이 원본과 달랐음 (학년 비교만 보류)
    created_at     TEXT NOT NULL,
    PRIMARY KEY (user_id, child_id)
);
-- 15번 가입: 보호자 프로필 (동의·별명·지역). 지원 항목 원본(supportTags)은 저장하지 않는다.
CREATE TABLE IF NOT EXISTS guardian_profiles (
    user_id        TEXT PRIMARY KEY,
    nickname       TEXT NOT NULL,
    region_code    TEXT NOT NULL,
    consent_signed INTEGER NOT NULL,
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL
);
-- 16번: 점수는 AES-256-GCM 암호문으로만 저장한다. 평문 점수 칸은 없다.
CREATE TABLE IF NOT EXISTS child_support_scores (
    child_id         TEXT PRIMARY KEY,
    guardian_user_id TEXT NOT NULL,
    input_state      TEXT NOT NULL,          -- selected / none_selected
    status           TEXT NOT NULL,          -- computed / pending_rule / ...
    score_ct         BLOB,
    score_nonce      BLOB,
    key_version      TEXT,
    rule_version     TEXT,
    updated_at       TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS game_sessions (
    session_id         TEXT PRIMARY KEY,
    owner_user_id      TEXT NOT NULL,
    child_id           TEXT NOT NULL,
    grade              INTEGER NOT NULL,
    game_id            TEXT NOT NULL,
    domain             TEXT NOT NULL,
    level              INTEGER NOT NULL,
    form_id            TEXT NOT NULL,
    session_no_overall INTEGER NOT NULL,
    session_no_game    INTEGER NOT NULL,
    started_at         TEXT NOT NULL,
    started_date_kst   TEXT NOT NULL,
    status             TEXT NOT NULL,
    stopped_early      INTEGER NOT NULL DEFAULT 0,
    schema_version     TEXT NOT NULL,
    content_hash       TEXT NOT NULL,
    raw_json           TEXT NOT NULL,   -- 원본 (받은 그대로)
    server_checks_json TEXT NOT NULL,   -- 서버 검산·품질 표시 (해석 아님)
    analysis_json      TEXT,            -- 06~08번 해석 결과 (원본과 분리)
    analysis_version   TEXT,
    result_json        TEXT NOT NULL,   -- 처음 돌려준 응답 (재전송 때 그대로 반환)
    received_at        TEXT NOT NULL,
    out_of_order       INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_sessions_child_game
    ON game_sessions (child_id, game_id, session_no_game);
"""


class StoreError(Exception):
    """저장 실패 (디스크·잠금 등). 이 경우 전송 완료 응답을 주면 안 된다."""


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


class SqliteStore:
    def __init__(self, path: str):
        self.path = path
        if path != ":memory:":
            folder = os.path.dirname(os.path.abspath(path))
            os.makedirs(folder, exist_ok=True)
        # 요청이 스레드풀에서 실행되므로 연결 하나를 잠금으로 보호한다.
        self._conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()      # 가입 트랜잭션 안에서 개별 메서드가 다시 잠글 수 있게 재진입 잠금
        self._in_tx = False
        with self._lock:
            self._conn.executescript(SCHEMA)
            cols = {r["name"] for r in self._conn.execute("PRAGMA table_info(child_links)")}
            if "grade_conflict" not in cols:          # 14번 DB 파일을 그대로 이어 쓰는 경우
                self._conn.execute("ALTER TABLE child_links ADD COLUMN grade_conflict INTEGER NOT NULL DEFAULT 0")

    @contextmanager
    def transaction(self):
        """여러 저장을 한 트랜잭션으로 묶는다 (가입: 프로필·연결·점수). 예외가 나면 전부 되돌린다."""
        with self._lock:
            if self._in_tx:                       # 이미 열린 트랜잭션 안
                yield
                return
            try:
                self._conn.execute("BEGIN IMMEDIATE")
            except sqlite3.Error as exc:
                raise StoreError(type(exc).__name__) from exc
            self._in_tx = True
            try:
                yield
            except BaseException:
                self._conn.execute("ROLLBACK")
                raise
            else:
                try:
                    self._conn.execute("COMMIT")
                except sqlite3.Error as exc:
                    self._conn.execute("ROLLBACK")
                    raise StoreError(type(exc).__name__) from exc
            finally:
                self._in_tx = False

    # ---------- 점검 ----------
    def ping(self) -> bool:
        try:
            with self._lock:
                self._conn.execute("SELECT 1").fetchone()
            return True
        except sqlite3.Error:
            return False

    # ---------- 보호자·자녀 연결 (가입은 15번에서 구현, 여기서는 확인만) ----------
    def add_child_link(self, user_id: str, child_id: str, grade: Optional[int]) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO child_links (user_id, child_id, grade, created_at) VALUES (?,?,?,?)",
                (user_id, child_id, grade, now_iso()))

    def get_child_link(self, user_id: str, child_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                "SELECT user_id, child_id, grade, grade_conflict FROM child_links WHERE user_id=? AND child_id=?",
                (user_id, child_id)).fetchone()
        return dict(row) if row else None

    def claim_child(self, user_id: str, child_id: str, grade: int) -> Dict[str, Any]:
        """15번: 자녀 ID 연결. created / existing / foreign.
        한 자녀 ID 는 한 보호자만 갖는다. 원본 학년은 덮어쓰지 않고, 다르면 grade_conflict 표시만 한다."""
        try:
            with self.transaction():
                owner = self._conn.execute("SELECT user_id, grade, grade_conflict FROM child_links WHERE child_id=? LIMIT 1",
                                           (child_id,)).fetchone()
                if owner is None:
                    self._conn.execute(
                        "INSERT INTO child_links (user_id, child_id, grade, grade_conflict, created_at) VALUES (?,?,?,0,?)",
                        (user_id, child_id, grade, now_iso()))
                    return {"status": "created", "grade": grade, "grade_conflict": False}
                if owner["user_id"] != user_id:
                    return {"status": "foreign"}
                conflict = bool(owner["grade_conflict"]) or owner["grade"] != grade
                if conflict and not owner["grade_conflict"]:
                    self._conn.execute("UPDATE child_links SET grade_conflict=1 WHERE user_id=? AND child_id=?",
                                       (user_id, child_id))
                return {"status": "existing", "grade": owner["grade"], "grade_conflict": conflict}
        except sqlite3.Error as exc:
            raise StoreError(type(exc).__name__) from exc

    def upsert_guardian_profile(self, user_id: str, nickname: str, region_code: str) -> None:
        now = now_iso()
        try:
            with self._lock:
                self._conn.execute(
                    """INSERT INTO guardian_profiles (user_id, nickname, region_code, consent_signed, created_at, updated_at)
                       VALUES (?,?,?,1,?,?)
                       ON CONFLICT(user_id) DO UPDATE SET nickname=excluded.nickname,
                         region_code=excluded.region_code, updated_at=excluded.updated_at""",
                    (user_id, nickname, region_code, now, now))
        except sqlite3.Error as exc:
            raise StoreError(type(exc).__name__) from exc

    def save_support_score(self, *, child_id: str, guardian_user_id: str, input_state: str, status: str,
                           score_ct=None, score_nonce=None, key_version=None, rule_version=None) -> None:
        """점수 칸 저장. computed 가 아니면 암호문 칸은 비운다 (0점으로 대체하지 않는다)."""
        try:
            with self._lock:
                self._conn.execute(
                    """INSERT INTO child_support_scores (child_id, guardian_user_id, input_state, status, score_ct,
                         score_nonce, key_version, rule_version, updated_at) VALUES (?,?,?,?,?,?,?,?,?)
                       ON CONFLICT(child_id) DO UPDATE SET guardian_user_id=excluded.guardian_user_id,
                         input_state=excluded.input_state, status=excluded.status, score_ct=excluded.score_ct,
                         score_nonce=excluded.score_nonce, key_version=excluded.key_version,
                         rule_version=excluded.rule_version, updated_at=excluded.updated_at""",
                    (child_id, guardian_user_id, input_state, status, score_ct, score_nonce, key_version,
                     rule_version, now_iso()))
        except sqlite3.Error as exc:
            raise StoreError(type(exc).__name__) from exc

    def get_support_score_row(self, child_id: str, guardian_user_id: str) -> Optional[Dict[str, Any]]:
        """서버 내부용: 연결된 보호자 본인의 행만 돌려준다 (암호문 그대로)."""
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM child_support_scores WHERE child_id=? AND guardian_user_id=?",
                (child_id, guardian_user_id)).fetchone()
        return dict(row) if row else None

    # ---------- 한 판 ----------
    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM game_sessions WHERE session_id=?", (session_id,)).fetchone()
        return dict(row) if row else None

    def numbering_info(self, child_id: str, game_id: str, session_no_game: int, session_id: str) -> Dict[str, bool]:
        """같은 아이·게임의 실행 번호 중복(다른 session_id)과 늦은 도착 여부."""
        with self._lock:
            dup = self._conn.execute(
                "SELECT 1 FROM game_sessions WHERE child_id=? AND game_id=? AND session_no_game=? AND session_id<>? LIMIT 1",
                (child_id, game_id, session_no_game, session_id)).fetchone()
            later = self._conn.execute(
                "SELECT 1 FROM game_sessions WHERE child_id=? AND game_id=? AND session_no_game>? LIMIT 1",
                (child_id, game_id, session_no_game)).fetchone()
        return {"duplicate_number": dup is not None, "out_of_order": later is not None}

    def save_session(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        """저장을 시도한다. 결과 종류: created / duplicate / content_conflict / owner_mismatch.

        검사와 저장을 한 트랜잭션(BEGIN IMMEDIATE)에서 해서 동시에 같은 번호가 들어와도 한 건만 남는다.
        """
        try:
            with self._lock:
                c = self._conn
                c.execute("BEGIN IMMEDIATE")
                try:
                    row = c.execute("SELECT * FROM game_sessions WHERE session_id=?", (rec["session_id"],)).fetchone()
                    if row is not None:
                        c.execute("ROLLBACK")
                        row = dict(row)
                        if row["owner_user_id"] != rec["owner_user_id"]:
                            return {"outcome": "owner_mismatch"}          # 기존 내용은 돌려주지 않는다
                        if row["content_hash"] != rec["content_hash"]:
                            return {"outcome": "content_conflict"}
                        return {"outcome": "duplicate", "row": row}
                    cols = ("session_id", "owner_user_id", "child_id", "grade", "game_id", "domain", "level",
                            "form_id", "session_no_overall", "session_no_game", "started_at", "started_date_kst",
                            "status", "stopped_early", "schema_version", "content_hash", "raw_json",
                            "server_checks_json", "analysis_json", "analysis_version", "result_json",
                            "received_at", "out_of_order")
                    c.execute(f"INSERT INTO game_sessions ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                              tuple(rec[k] for k in cols))
                    c.execute("COMMIT")
                    return {"outcome": "created"}
                except Exception:
                    try:
                        c.execute("ROLLBACK")
                    except sqlite3.Error:
                        pass
                    raise
        except sqlite3.Error as exc:
            raise StoreError(str(type(exc).__name__)) from exc

    def list_session_json(self, child_id: str) -> list:
        """17번: 한 아이의 저장된 원본 한 판들 (실행 번호 순). 진행 수치를 DB 기록에서 다시 계산할 때 쓴다."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT raw_json FROM game_sessions WHERE child_id=? ORDER BY game_id, session_no_game, started_at",
                (child_id,)).fetchall()
        return [json.loads(r["raw_json"]) for r in rows]

    def count_sessions(self) -> int:
        with self._lock:
            return self._conn.execute("SELECT COUNT(*) FROM game_sessions").fetchone()[0]
