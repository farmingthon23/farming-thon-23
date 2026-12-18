"""17번 시험 도우미: 진짜 HTTP 서버를 띄우고(uvicorn 스레드), 실제 수집기(Node)로 보내고, 원본과 DB 를 대조한다.
합성·개발용 익명 자료만 쓴다. 토큰은 개발용 모의 토큰(dev:<id>)이다.
"""
from __future__ import annotations

import copy
import json
import pathlib
import shutil
import subprocess
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone

import uvicorn

from analysis03.adapter import analyze_session
from analysis03.progress import recompute_progress  # noqa: F401  (시험에서 같이 쓴다)
from app.config import Settings, build_cors_origins
from app.main import create_app

ROOT = pathlib.Path(__file__).resolve().parents[1]
RECORDS = ROOT / "dev_records17"            # 실제 게임 코드(자동 로봇)가 만든 개발용 기록
KST = timezone(timedelta(hours=9))
NODE = shutil.which("node")

# 파일 이름 → (게임, 게임별 실행 번호). 로봇은 페이지를 새로 열 때마다 번호가 1부터라 번호만 이어 붙인다.
ORDER = [("seq_tap", 1), ("digit_back", 1), ("sign_search", 1), ("go_nogo", 1), ("pattern_pick", 1),
         ("rule_shift_L1", 1), ("rule_shift_L4", 2), ("word_pic", 1), ("num_sense", 1), ("sound_same", 1),
         ("pic_match", 1), ("seq_tap_early_stop", 2)]


def load_records(child_id="haneul01", grade=2):
    """개발용 기록 12판을 읽어 실행 번호만 이어 붙인다 (그 밖의 내용은 그대로)."""
    out = []
    for i, (name, no_game) in enumerate(ORDER, start=1):
        s = json.loads((RECORDS / f"{name}.session.json").read_text(encoding="utf-8"))
        s["session_no_overall"], s["session_no_game"] = i, no_game
        s["child_id"], s["grade"] = child_id, grade
        out.append((name, s))
    return out


def clone_as(session, **over):
    """같은 판의 변형(새 UUID). 늦은 도착·순번 시험용 모의 변형이다."""
    s = copy.deepcopy(session)
    s["session_id"] = str(uuid.uuid4())
    s.update(over)
    return s


def write_files(tmp, sessions):
    paths = []
    for i, s in enumerate(sessions):
        p = pathlib.Path(tmp) / f"s{i}.json"
        p.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
        paths.append(str(p))
    return paths


class LiveServer:
    """FastAPI 앱을 실제 포트에서 연다 (모의 호출이 아니라 HTTP 로 받는다)."""

    def __init__(self, tmp_path, entrypoint="analysis03.adapter:analyze_session", signup_service=None):
        self.settings = Settings(app_env="dev", auth_mode="dev", db_path=str(pathlib.Path(tmp_path) / "live.sqlite3"),
                                 cors_origins=build_cors_origins(None, []), analysis_entrypoint=entrypoint)
        self.app = create_app(self.settings, signup_service=signup_service)
        cfg = uvicorn.Config(self.app, host="127.0.0.1", port=0, log_level="error")
        self.server = uvicorn.Server(cfg)
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def __enter__(self):
        self.thread.start()
        for _ in range(100):
            if self.server.started:
                break
            time.sleep(0.05)
        port = self.server.servers[0].sockets[0].getsockname()[1]
        self.base = f"http://127.0.0.1:{port}"
        return self

    def __exit__(self, *exc):
        self.server.should_exit = True
        self.thread.join(timeout=5)

    @property
    def store(self):
        return self.app.state.store


def run_node(scenario, live, owner, child_id, grade, paths):
    """web03/scenario17.mjs (실제 collector.mjs + sender.mjs)를 실행해 결과 JSON 을 돌려준다."""
    cmd = [NODE, str(ROOT / "web03" / "scenario17.mjs"), scenario, live.base, f"dev:{owner}", owner, child_id,
           str(grade), *paths]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-500:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def signup(live, owner, child_id, grade, body_over=None):
    import urllib.request
    body = {"nickname": "하늘맘", "regionCode": "seoul-gangnam", "childId": child_id, "childGrade": grade,
            "supportTags": ["voucher", "care_gap"], "consentSigned": True}
    body.update(body_over or {})
    req = urllib.request.Request(live.base + "/api/v1/guardian/signup", data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer dev:{owner}"})
    try:
        with urllib.request.urlopen(req) as res:
            return res.status, json.loads(res.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def kst_date(started_at):
    return datetime.fromisoformat(started_at.replace("Z", "+00:00")).astimezone(KST).strftime("%Y-%m-%d")


def compare_session(orig, row):
    """원본 ↔ 저장(raw_json) ↔ 서버 칸 ↔ 분석기(analysis_json) 대조. {항목: (기대, 실측, 일치)} 를 돌려준다."""
    saved = json.loads(row["raw_json"])
    # 분석기 입력은 '저장된 원본'이다. 서버는 보류 판(성급한 터치 등)에는 분석을 돌리지 않아 analysis_json 이 비므로,
    # 분석기(step03)를 저장된 원본에 직접 돌려 대조한다.
    ana = analyze_session(saved)
    om = [t for t in orig["trials"] if not t["is_practice"]]
    sm = [t for t in saved["trials"] if not t["is_practice"]]
    key = lambda t: (t["trial_no"], t["is_correct_first"], t["hint_count"], t["rt_ms"], t["result"])
    checks = {
        "session_id(UUID)": (orig["session_id"], row["session_id"]),
        "level": (orig["level"], row["level"]),
        "form_id": (orig["form_id"], row["form_id"]),
        "session_no_overall": (orig["session_no_overall"], row["session_no_overall"]),
        "session_no_game": (orig["session_no_game"], row["session_no_game"]),
        "KST 날짜": (kst_date(orig["started_at"]), row["started_date_kst"]),
        "본 문항 수": (len(om), len(sm)),
        "연습 문항 수": (len(orig["trials"]) - len(om), len(saved["trials"]) - len(sm)),
        "문항별 정답·힌트·반응시간": ([key(t) for t in om], [key(t) for t in sm]),
    }
    if ana:
        q = ana["quality"]
        checks["분석기 본 문항 수"] = (len(om), q["played"]["numerator"])
        checks["분석기 힌트 사용"] = (any(t["hint_count"] > 0 for t in om), q["hint_used"])
        # 기억 게임 조기 종료의 '불완전 완료'는 quality07 이 예외로 처리하므로 예외 적용 뒤의 입력 오류를 본다
        checks["분석기 입력 오류(조기종료 예외 뒤)"] = ([], q["input_errors"])
    return {k: (e, a, e == a) for k, (e, a) in checks.items()}
