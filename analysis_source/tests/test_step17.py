"""17번: 가입 → 웹 수집(collector) → 기기 저장(오프라인 대기열) → 서버 → 개발 DB → 분석기(통계)까지 실제 연결 시험.

- 서버는 실제 HTTP(uvicorn), 수집기는 실제 web03/collector.mjs·sender.mjs(Node), DB 는 개발용 SQLite 파일이다.
- 게임 기록은 실제 게임 코드(edu-bridge-web/child)를 자동 로봇으로 돌려 만든 개발용 기록이다 (dev_records17/).
  로봇은 시간을 0.08배로 줄이므로 반응시간이 사람 기록과 다르다.
- 가입 점수 계산기는 모의(기본: 미산출, 일부 시험: 가짜 점수)이며 24번 산식 연결 후 다시 확인할 목록은 README_17.md 에 있다.
"""
from __future__ import annotations

import json
import sqlite3

import pytest

from analysis03.progress import recompute_progress
from .live17 import (NODE, ROOT, RECORDS, LiveServer, clone_as, compare_session, kst_date, load_records, run_node,
                     signup, write_files)

pytestmark = pytest.mark.skipif(NODE is None or not RECORDS.exists(), reason="node 또는 dev_records17 없음")
OWNER, CHILD, GRADE = "guardian-a", "haneul01", 2


@pytest.fixture
def live(tmp_path):
    with LiveServer(tmp_path) as srv:
        status, body = signup(srv, OWNER, CHILD, GRADE)          # 15번 합성 가입으로 시작
        assert (status, body) == (200, {"status": "linked"})
        yield srv


def rows(live):
    with sqlite3.connect(live.store.path) as db:
        db.row_factory = sqlite3.Row
        return [dict(r) for r in db.execute("select * from game_sessions order by session_no_overall")]


# ---------- 1. 한 게임의 한 판을 끝까지: 원본 ↔ 저장 ↔ 서버 ↔ 분석기 ----------
def test_one_game_end_to_end_matches_everywhere(live, tmp_path):
    name, orig = load_records()[0]                               # seq_tap
    r = run_node("send_all", live, OWNER, CHILD, GRADE, write_files(tmp_path, [orig]))
    assert [x["status"] for x in r["log"]] == [201] and r["pending"] == 0     # 서버 확인 후 대기 항목이 사라짐
    saved = rows(live)
    assert len(saved) == 1
    bad = {k: v for k, v in compare_session(orig, saved[0]).items() if not v[2]}
    assert not bad, bad
    assert saved[0]["child_id"] == CHILD and saved[0]["grade"] == GRADE      # 가입 정보가 세션의 child_id·grade 로 이어짐


# ---------- 2. 중복·응답 유실·오프라인(다음 날)·늦은 도착 ----------
def test_same_session_twice_stays_one_row(live, tmp_path):
    _, orig = load_records()[0]
    r = run_node("dup", live, OWNER, CHILD, GRADE, write_files(tmp_path, [orig]))
    assert r["queued_rows"] == 1 and r["pending"] == 0                       # 수집기: 같은 판은 대기열에 한 건
    # 서버 응답: 처음 한 번만 저장(201), 서버에 직접 다시 보낸 두 번은 '이미 있음'(200 duplicate)
    assert [(x["status"], x["duplicate"]) for x in r["log"]] == [(201, False), (200, True), (200, True)]
    assert all(d == {"stored": True, "session_id": orig["session_id"]} for d in r["direct"])
    assert len(rows(live)) == 1                                              # DB 는 한 건


def test_lost_response_after_save_is_resent_once(live, tmp_path):
    _, orig = load_records()[0]
    r = run_node("lost_ack", live, OWNER, CHILD, GRADE, write_files(tmp_path, [orig]))
    assert r["pending_after_lost"] == 1 and r["pending_after_retry"] == 0    # 유실 뒤에는 남고, 재전송 확인 뒤에는 사라짐
    assert [(x["status"], x["duplicate"]) for x in r["log"]] == [(201, False), (200, True)]
    assert len(rows(live)) == 1


def test_offline_finish_then_send_next_day_keeps_original_kst_date(live, tmp_path):
    _, orig = load_records()[0]
    orig = clone_as(orig, started_at="2026-12-18T15:30:00.000Z")             # 한국 시간으로는 12-19 (UTC 날짜와 다름)
    r = run_node("offline", live, OWNER, CHILD, GRADE, write_files(tmp_path, [orig]))
    assert r["pending_offline"] == 1 and r["pending_online"] == 0
    [row] = rows(live)
    assert row["started_date_kst"] == "2026-12-19" == kst_date(orig["started_at"])   # 전송한 날이 아니라 시작한 날(KST)


def test_late_arrival_recovers_numbering_without_double_counting(live, tmp_path):
    _, base = load_records()[0]
    s1 = clone_as(base, session_no_game=1, session_no_overall=1)
    s2 = clone_as(base, session_no_game=2, session_no_overall=2)
    s3 = clone_as(base, session_no_game=3, session_no_overall=3)
    # 2번째·3번째가 먼저 도착하고 1번째가 늦게 도착한다
    r = run_node("send_all", live, OWNER, CHILD, GRADE, write_files(tmp_path, [s2, s3]))
    assert [x["status"] for x in r["log"]] == [201, 201]
    gap = recompute_progress(live.store.list_session_json(CHILD))
    assert gap["history"][0]["speed_status"] == "pending"                    # 1번이 비어 있는 동안 속도 수치 보류
    r = run_node("send_all", live, OWNER, CHILD, GRADE, write_files(tmp_path, [s1]))
    assert r["log"][0]["status"] == 201 and "arrived_out_of_order" in r["log"][0]["flags"]
    ok = recompute_progress(live.store.list_session_json(CHILD))
    assert ok["sessions"] == 3 and len(rows(live)) == 3                       # 판이 세 건, 이력도 세 건
    h = ok["history"][0]
    assert h["speed_status"] == "available" and len(h["timeline"]) == 3       # 순번이 이어지면 진행 수치 계산
    # 늦은 판을 다시 보내도(중복) 이력이 늘지 않는다
    run_node("send_all", live, OWNER, CHILD, GRADE, write_files(tmp_path, [s1]))
    again = recompute_progress(live.store.list_session_json(CHILD))
    assert again == ok and len(rows(live)) == 3


# ---------- 3. 10종 개발용 기록을 순서대로 ----------
def test_all_ten_games_reach_db_and_match(live, tmp_path):
    recs = load_records()
    r = run_node("send_all", live, OWNER, CHILD, GRADE, write_files(tmp_path, [s for _, s in recs]))
    assert [x["status"] for x in r["log"]] == [201] * 12 and r["pending"] == 0
    saved = {x["session_id"]: x for x in rows(live)}
    assert len(saved) == 12
    for name, orig in recs:
        bad = {k: v for k, v in compare_session(orig, saved[orig["session_id"]]).items() if not v[2]}
        assert not bad, (name, bad)
    assert {x["game_id"] for x in saved.values()} == {s["game_id"] for _, s in recs}
    assert len({s["game_id"] for _, s in recs}) == 10                        # 10종이 모두 서버 DB 에 도착


def test_special_cases(live, tmp_path):
    recs = dict(load_records())
    # seq_tap 조기 종료: 보류가 아니라 표시만 (stopped_early_kept), 본 문항이 기대보다 적어도 too_few 로 막지 않는다
    r = run_node("send_all", live, OWNER, CHILD, GRADE, write_files(tmp_path, [recs["seq_tap_early_stop"]]))
    assert "stopped_early_kept" in r["log"][0]["flags"]
    # go_nogo 정상 무입력: 정답이고 반응시간은 비어 있다. 무응답으로 세지 않아 no_response_over_limit 이 아니다
    gn = recs["go_nogo"]
    silent = [t for t in gn["trials"] if not t["is_practice"] and t["extra"].get("signal") == "nogo"
              and t["is_correct_first"] and t["rt_ms"] is None]
    assert len(silent) == 3
    r = run_node("send_all", live, OWNER, CHILD, GRADE, write_files(tmp_path, [gn]))
    row = [x for x in rows(live) if x["game_id"] == "go_nogo"][0]
    assert "no_response_over_limit" not in json.loads(row["server_checks_json"])["quality"]["analysis"]["hold_reasons"]
    # rule_shift 1단계(전환 0회)와 4단계(전환 1회)
    for key, want in (("rule_shift_L1", 0), ("rule_shift_L4", 1)):
        s = recs[key]
        assert s["summary"]["n_switch_trials"] == want
        run_node("send_all", live, OWNER, CHILD, GRADE, write_files(tmp_path, [s]))
    # sound_same 응답 편향: 정상은 편향 없음, 한쪽으로 몰린 변형은 response_bias 로 보류
    ss = recs["sound_same"]
    biased = clone_as(ss, session_no_game=2, session_no_overall=20)
    for t in biased["trials"]:
        if not t["is_practice"]:
            t["extra"]["first_choice_idx"] = 0
    biased["summary"]["response_bias"] = 1.0
    run_node("send_all", live, OWNER, CHILD, GRADE, write_files(tmp_path, [ss, biased]))
    by = {x["session_id"]: json.loads(x["server_checks_json"])["quality"]["analysis"]["hold_reasons"] for x in rows(live)}
    assert "response_bias" not in by[ss["session_id"]] and "response_bias" in by[biased["session_id"]]


def test_unreceived_game_is_not_counted_as_success(live, tmp_path):
    recs = load_records()[:3]                                                # 3종만 보낸다
    run_node("send_all", live, OWNER, CHILD, GRADE, write_files(tmp_path, [s for _, s in recs]))
    received = {x["game_id"] for x in rows(live)}
    assert received == {"seq_tap", "digit_back", "sign_search"}
    assert len({"go_nogo", "pattern_pick", "rule_shift", "word_pic", "num_sense", "sound_same", "pic_match"} & received) == 0


# ---------- 5. 가입 연결·권한 ----------
def test_signup_identity_flows_to_session_and_other_account_is_rejected(live, tmp_path):
    _, orig = load_records()[0]
    # 다른 계정이 같은 childId 로 가입하면 거절되고 연결은 바뀌지 않는다
    status, body = signup(live, "guardian-b", CHILD, GRADE)
    assert status == 403 and body == {"error": "child_not_allowed", "field": "childId"}
    # 같은 사용자의 가입 재시도는 연결·점수 줄을 늘리지 않는다
    assert signup(live, OWNER, CHILD, GRADE)[1] == {"status": "already_linked"}
    with sqlite3.connect(live.store.path) as db:
        assert db.execute("select count(*) from child_links").fetchone()[0] == 1
        assert db.execute("select count(*) from child_support_scores").fetchone()[0] == 1
    # 다른 계정으로는 이 아이의 판을 보낼 수 없다 (수집기가 서버 403 을 '막힘'으로 처리하고 저장 0건)
    r = run_node("send_all", live, "guardian-b", CHILD, GRADE, write_files(tmp_path, [orig]))
    assert r["log"][0]["status"] == 403 and r["pending"] == 0 and len(rows(live)) == 0
    # 같은 사용자 재시도는 저장 건수를 늘리지 않는다
    for _ in range(2):
        run_node("send_all", live, OWNER, CHILD, GRADE, write_files(tmp_path, [orig]))
    assert len(rows(live)) == 1


# ---------- 6. 가입 정보가 게임 요청·오프라인 목록·분석 입력에 들어가지 않는다 ----------
def test_signup_fields_and_score_never_enter_game_path(live, tmp_path):
    _, orig = load_records()[0]
    r = run_node("privacy", live, OWNER, CHILD, GRADE, write_files(tmp_path, [orig]))
    secrets = ["하늘맘", "seoul-gangnam", "voucher", "care_gap", "0.4321", "SECRET-TOKEN", "nickname", "regionCode",
               "supportTags", "consentSigned", "socialScore"]
    for place in ("request_body", "offline_list"):
        for word in secrets:
            assert word not in r[place], (place, word)
    # 전송·저장 뒤: 게임 기록 표(game_sessions)와 분석 결과에도 없다
    run_node("send_all", live, OWNER, CHILD, GRADE, write_files(tmp_path, [orig]))
    with sqlite3.connect(live.store.path) as db:
        dump = json.dumps([list(x) for x in db.execute("select * from game_sessions")], ensure_ascii=False, default=str)
    for word in secrets[:6]:
        assert word not in dump, word
    # 서버는 게임 기록에 이런 항목이 붙어 오면 거절한다
    import urllib.request, urllib.error
    bad = dict(orig, nickname="하늘맘")
    req = urllib.request.Request(live.base + "/api/v1/sessions", data=json.dumps(bad).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer dev:{OWNER}"})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req)
    assert e.value.code == 422


# ---------- 통계 단계(분석 연결)까지: 일반 속도로 늘린 모의 변형 ----------
def _normal_speed(session, factor=12.5):
    """자동 로봇은 시간을 0.08배로 줄여 모든 판이 '성급한 터치'로 보류된다. 반응시간을 1/0.08 배로 되돌린 모의 변형이다
    (실제 일반 속도 기록이 아니다 — 일반 속도 개발용 로그가 생기면 그것으로 바꿔 다시 확인)."""
    s = json.loads(json.dumps(session))
    for t in s["trials"]:
        for k in ("rt_ms", "rt_after_help_ms", "presented_at_ms", "input_enabled_at_ms"):
            if t.get(k) is not None:
                t[k] = round(t[k] * factor)
    if "rt_median_ms" in s["summary"] and s["summary"]["rt_median_ms"] is not None:
        s["summary"]["rt_median_ms"] = round(s["summary"]["rt_median_ms"] * factor)
    return s


def test_normal_speed_variant_reaches_statistics_stage(live, tmp_path):
    recs = load_records()
    fast = dict(recs)["seq_tap"]
    slow = clone_as(_normal_speed(fast), session_no_game=2, session_no_overall=30)
    r = run_node("send_all", live, OWNER, CHILD, GRADE, write_files(tmp_path, [fast, slow]))
    assert [x["status"] for x in r["log"]] == [201, 201]
    by = {x["session_id"]: x for x in rows(live)}
    # 빠른 로봇 판: 서버가 분석을 보류한다 (분석 파이프라인 미실행)
    assert json.loads(by[fast["session_id"]]["server_checks_json"])["quality"]["analysis"]["eligible"] is False
    assert by[fast["session_id"]]["analysis_json"] in (None, "null")
    # 일반 속도 변형: 분석 가능 → step03 분석 결과가 analysis_json 에 저장됨 (원본 raw_json 과 별도 칸)
    row = by[slow["session_id"]]
    assert json.loads(row["server_checks_json"])["quality"]["analysis"]["eligible"] is True
    ana = json.loads(row["analysis_json"])
    assert ana["quality"]["quality"] == "eligible" and ana["quality"]["session_id"] == slow["session_id"]
    assert json.loads(row["raw_json"])["trials"] == slow["trials"]
    # 통계: 같은 입력을 기존 방식(analysis03 직접 호출)으로 돌린 값과 같다
    from analysis03.adapter import analyze_session
    assert ana == analyze_session(slow)
