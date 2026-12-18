"""17번: 실제 게임 코드(edu-bridge-web/child)를 헤드리스 크롬에서 자동 로봇(?auto=1)으로 끝까지 돌려
게임이 내보내는 한 판(game_end 의 session)을 파일로 모은다.

- 게임 코드는 수정하지 않는다. 아이 정보는 window.EduSession 만 주입해 가입한 childId·학년을 쓴다.
- 로봇은 시간을 0.08배로 줄여 돌리므로 rt_ms 가 실제 사람 기록과 다르다 (개발용 기록이다).
- 결과 파일: <출력폴더>/<이름>.session.json  (서버로 보내는 최종 형태와 같다)

사용: python scripts/run_games17.py <child 폴더(edu-bridge-web/child)> <출력폴더> <child_id> <grade>
"""
import functools
import http.server
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

# 시험 계획: (파일 이름, 게임 폴더, 로봇 주소 옵션)
PLAN = [
    ("seq_tap", "g01", "lv=3&skill=0.95&hint=0"),
    ("digit_back", "g02", "lv=3&skill=0.95&hint=0"),
    ("sign_search", "g03", "lv=3&skill=0.95&hint=0"),
    ("go_nogo", "g04", "lv=3&skill=0.95&hint=0"),
    ("pattern_pick", "g05", "lv=3&skill=0.95&hint=0"),
    ("rule_shift_L1", "g06", "lv=1&skill=0.95&hint=0"),
    ("rule_shift_L4", "g06", "lv=4&skill=0.95&hint=0"),
    ("word_pic", "g07", "lv=3&skill=0.95&hint=0"),
    ("num_sense", "g08", "lv=3&skill=0.95&hint=0"),
    ("sound_same", "g09", "lv=3&skill=0.95&hint=0"),
    ("pic_match", "g10", "lv=3&skill=0.95&hint=0"),
    ("seq_tap_early_stop", "g01", "lv=6&skill=0.0&hint=0"),     # 일부러 못 맞혀 조기 종료 경로를 본다
]


def serve(root):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=root)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    handler.log_message = lambda *a, **k: None
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main(child_dir, out_dir, child_id, grade, only=None):
    os.makedirs(out_dir, exist_ok=True)
    web_root = os.path.dirname(os.path.abspath(child_dir))          # edu-bridge-web
    httpd = serve(web_root)
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    inject = "window.EduSession={get(){return {child_id:%s,grade:%d};}};" % (json.dumps(child_id), int(grade))
    results = {}
    with sync_playwright() as p:
        # 크롬 위치를 CHROME_PATH 로 지정할 수 있다. 없으면 playwright 가 설치한 크롬을 쓴다 (playwright install chromium)
        browser = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None, args=["--no-sandbox", "--disable-background-networking"])
        for name, folder, opts in PLAN:
            if only and name not in only:
                continue
            page = browser.new_page()
            page.add_init_script(inject)
            errors = []
            page.on("pageerror", lambda e, errors=errors: errors.append(str(e)[:200]))
            page.goto(f"{base}/child/games/{folder}/?auto=1&{opts}")
            try:
                page.wait_for_function("window.__DONE === true", timeout=180000)
            except Exception:
                results[name] = {"ok": False, "reason": "timeout", "errors": errors}
                page.close()
                continue
            events = page.evaluate("window.__EDU_EVENTS||[]")
            sessions = [e["payload"]["session"] for e in events if e["type"] == "game_end"]
            for i, s in enumerate(sessions):
                fn = f"{name}.session.json" if len(sessions) == 1 else f"{name}_{i + 1}.session.json"
                with open(os.path.join(out_dir, fn), "w", encoding="utf-8") as f:
                    json.dump(s, f, ensure_ascii=False, indent=1)
            results[name] = {"ok": bool(sessions), "sessions": len(sessions), "errors": errors,
                             "status": [s["status"] for s in sessions]}
            page.close()
        browser.close()
    httpd.shutdown()
    print(json.dumps(results, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:] or None)
