"""시험 공통 준비: 합성·익명 자료만 쓴다 (실제 아이 정보·키 없음)."""
from __future__ import annotations

import copy
import json
import os
import sys

import pytest
from fastapi.testclient import TestClient

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)
# 익명 예시 폴더가 프로젝트 안에 들어 있으므로 기본으로 지정한다 (다른 곳을 쓰려면 환경변수로 덮어쓰기)
os.environ.setdefault("ANALYZER_SAMPLES", os.path.join(ROOT_DIR, "analyzer_samples"))

from app.config import Settings, build_cors_origins   # noqa: E402
from app.main import create_app                         # noqa: E402

CHILD = "anon-test-001"      # 보호자 A 의 2학년 자녀 (합성)
SID = "11111111-2222-4333-8444-555555555551"
HEAD_A = {"Authorization": "Bearer dev:guardian-a"}
HEAD_B = {"Authorization": "Bearer dev:guardian-b"}


def seq_tap_trial(no, practice=False, correct=True, rt=1200, level=3, hint=0):
    """① seq_tap 문항 한 건 (합성)."""
    result = "correct_first" if correct and not hint else ("correct_after_hint" if hint else "failed")
    return {
        "trial_no": no, "level": level, "item_id": f"sq_B_{'P' if practice else 'L03_'}{no:02d}",
        "is_practice": practice, "load": 3, "load_unit": "cells",
        "presented_at_ms": 1000 * no, "input_enabled_at_ms": 1000 * no + 250, "rt_ms": rt,
        "is_correct_first": bool(correct and not hint), "result": result,
        "wrong_count": 0 if correct else 1, "hint_count": hint, "hint_level_max": 1 if hint else 0,
        "retry_count": 0, "rt_after_help_ms": None, "error_type": [] if correct else ["swap"],
        "extra": {"target_seq": [2, 6, 8], "direction": "forward", "input_seq": [2, 6, 8]},
    }


def normal_session(session_id=SID, child=CHILD, grade=2, no_game=1, no_overall=1):
    """정상 완료 한 판: 본 문항 10개 중 9개 첫 시도 정답, 힌트 없음 → 클리어."""
    rts = [1200, 1300, 1100, 1500, 1400, 1250, 1350, 1450, 1150, 2000]
    trials = [seq_tap_trial(1, True, rt=1500), seq_tap_trial(2, True, rt=1400)]
    for i, rt in enumerate(rts):
        trials.append(seq_tap_trial(3 + i, False, correct=(i != 9), rt=rt))
    return {
        "schema_version": "0.2.0", "session_id": session_id, "child_id": child, "grade": grade,
        "game_id": "seq_tap", "domain": "working_memory", "level": 3, "form_id": "B",
        "session_no_overall": no_overall, "session_no_game": no_game,
        "started_at": "2026-12-18T15:48:35.381Z", "duration_ms": 96400, "status": "completed",
        "device": {"os": "android", "screen_w_px": 1080, "screen_h_px": 2340},
        "app_version": "0.1.0", "motor_baseline_ms": 540,
        "level_result": {"passed": True, "finished": True, "hint_used": False, "first_try_acc": 0.9,
                         "expected_trials": 10, "played_trials": 10,
                         "pass_rule": "끝까지 + 힌트 0회 + 첫 시도 정답률 ≥ 0.8",
                         "level": 3, "next_level": 4, "max_level_cleared": False},
        "summary": {"n_trials": 10, "accuracy_rate": 0.9, "rt_median_ms": 1325, "hint_rate": 0,
                    "max_load": 3, "top_error_type": "swap"},
        "trials": trials,
    }


def make_settings(tmp_path=None, **over):
    path = ":memory:" if tmp_path is None else str(tmp_path / "t.sqlite3")
    base = dict(app_env="dev", auth_mode="dev", db_path=path, cors_origins=build_cors_origins(None, []))
    base.update(over)
    return Settings(**base)


def build_client(settings, store=None):
    app = create_app(settings, store=store)
    app.state.store.add_child_link("guardian-a", CHILD, 2)
    app.state.store.add_child_link("guardian-a", "anon-test-002", 2)
    app.state.store.add_child_link("guardian-a", "anon-test-003", 3)
    return TestClient(app), app


@pytest.fixture
def env(tmp_path):
    client, app = build_client(make_settings(tmp_path))
    return client, app


@pytest.fixture
def client(env):
    return env[0]


def post(client, body, headers=HEAD_A, raw=None, ctype="application/json; charset=utf-8"):
    data = raw if raw is not None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    h = dict(headers)
    h["Content-Type"] = ctype
    return client.post("/api/v1/sessions", content=data, headers=h)


def clone(d):
    return copy.deepcopy(d)
