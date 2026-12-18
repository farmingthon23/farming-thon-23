"""17번 4항: 서버 저장 결과를 기존 명령줄 검산(step03/audit11.py)과 비교한다.

사용(프로젝트 폴더에서): python scripts/compare17.py <step03 폴더> [출력 json]
 - 개발용 기록 12판을 실제 서버(HTTP)·수집기로 보낸 뒤, DB 에 저장된 원본을 audit11.py 에 그대로 넣어 결과를 맞춰 본다.
 - 원본 step03 폴더는 읽기만 하고 고치지 않는다 (임시 폴더에 복사해서 실행).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests.live17 import LiveServer, load_records, run_node, signup, write_files, compare_session  # noqa: E402
from analysis03.adapter import analyze_session  # noqa: E402

NEED = ["audit11.py", "session_reader.py", "quality07.py", "metrics08.py", "data_loader.py", "preprocessor.py",
        "statistics_analyzer.py", "feature_extractor.py", "quality_config.json", "sample.json"]


def main(step03_dir, out_json):
    work = tempfile.mkdtemp()
    cli = os.path.join(work, "cli")
    os.makedirs(os.path.join(cli, "analyzer_samples"))
    for f in NEED:
        shutil.copy(os.path.join(step03_dir, f), cli)
    recs = load_records()
    table = []
    with LiveServer(work) as live:
        signup(live, "guardian-a", "haneul01", 2)
        res = run_node("send_all", live, "guardian-a", "haneul01", 2, write_files(work, [s for _, s in recs]))
        import sqlite3
        with sqlite3.connect(live.store.path) as db:
            db.row_factory = sqlite3.Row
            rows = {r["session_id"]: dict(r) for r in db.execute("select * from game_sessions")}
        for name, orig in recs:
            row = rows.get(orig["session_id"])
            if row is None:
                table.append({"name": name, "game": orig["game_id"], "received": False})
                continue
            saved = json.loads(row["raw_json"])
            p = os.path.join(work, name + ".saved.json")
            open(p, "w", encoding="utf-8").write(json.dumps(saved, ensure_ascii=False))
            out = os.path.join(work, name + ".audit.json")
            r = subprocess.run([sys.executable, "audit11.py", "--input", p, "--output", out], cwd=cli, capture_output=True, text=True)
            if r.returncode != 0:
                table.append({"name": name, "game": orig["game_id"], "received": True, "cli_error": r.stderr[-300:]})
                continue
            a = json.load(open(out, encoding="utf-8"))["sessions"][0]
            mine = analyze_session(saved)["quality"]
            srv = json.loads(row["server_checks_json"])["quality"]["analysis"]
            diffs = [c["field"] for c in a["comparison"] if c["status"] == "different"]
            bad = [k for k, v in compare_session(orig, row).items() if not v[2]]
            table.append({
                "name": name, "game": orig["game_id"], "received": True,
                "server_hold": srv["hold_reasons"],                      # 서버(app/quality.py) 보류 사유
                "step03_reasons": mine["reasons"],                        # 서버에 붙인 analysis03 (quality07)
                "cli_reasons": a["reasons"],                              # 기존 CLI(audit11.py)
                "cli_quality": a["quality"], "analysis03_quality": mine["quality"],
                "same_as_cli": mine["reasons"] == a["reasons"] and mine["quality"] == a["quality"] and mine["input_errors"] == a["input_errors"],
                "summary_vs_recompute_differences": diffs,                # 게임이 적은 summary 와 CLI 재계산이 다른 항목
                "orig_vs_db_mismatch": bad,
            })
    result = {"sent": len(recs), "http_status": [x["status"] for x in res["log"]], "rows": table}
    json.dump(result, open(out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for t in table:
        print(t["name"].ljust(20), t.get("received"), "같음" if t.get("same_as_cli") else "다름", t.get("server_hold"),
              t.get("cli_reasons"), t.get("summary_vs_recompute_differences"), t.get("orig_vs_db_mismatch"))
    shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "compare17_result.json")
