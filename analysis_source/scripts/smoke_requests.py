"""실행 중인 서버(uvicorn)에 익명 합성 요청 9종을 보내 결과를 표로 보여 준다.

사용:  python scripts/smoke_requests.py [서버주소] [익명예시폴더]
  - 서버는 APP_ENV=dev, AUTH_MODE=dev, SEED_DEV_DATA=1 로 띄워야 한다 (README 참고).
  - 인증키·개인정보 없음. 개발용 토큰 'dev:<사용자id>' 와 합성 자료만 쓴다.
표준 라이브러리(urllib)만 사용한다.
"""
from __future__ import annotations

import copy
import json
import os
import sys
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
SAMPLES = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "analyzer_samples")
A = {"Authorization": "Bearer dev:dev-guardian-a"}
B = {"Authorization": "Bearer dev:dev-guardian-b"}
rows = []


def call(method, path, body=None, headers=None, raw=None, origin=None):
    data = raw if raw is not None else (json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None)
    h = dict(headers or {})
    if data is not None:
        h["Content-Type"] = "application/json; charset=utf-8"
    if origin:
        h["Origin"] = origin
    req = urllib.request.Request(BASE + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            txt = r.read().decode("utf-8")
            try:
                return r.status, json.loads(txt), dict(r.headers)
            except ValueError:               # CORS 사전 요청(OPTIONS)은 JSON 이 아닌 짧은 문장을 돌려준다
                return r.status, {"raw": txt}, dict(r.headers)
    except urllib.error.HTTPError as e:
        txt = e.read().decode("utf-8")
        try:
            return e.code, json.loads(txt), dict(e.headers)
        except ValueError:
            return e.code, {"raw": txt}, dict(e.headers)


def check(name, expect, got, ok, note=""):
    rows.append((name, expect, got, "통과" if ok else "실패", note))


def load(name):
    with open(os.path.join(SAMPLES, name), encoding="utf-8") as f:
        return json.load(f)


def sess(name, grade, sid=None):
    s = load(name)
    s["grade"] = grade           # 예시 파일의 grade 는 null(데모 아이)이라 로그인 학년을 넣는다
    if sid:
        s["session_id"] = sid
    return s


def main():
    import uuid
    st, b, _ = call("GET", "/health")
    check("/health", "200 ok", f"{st} {b.get('status')}", st == 200 and b.get("status") == "ok", json.dumps(b.get("storage"), ensure_ascii=False))

    # 1) 정상 (끝까지, 클리어 실패 한 판) - 로봇 예시이므로 반응시간이 비현실적 → 저장은 되고 분석은 보류
    s1 = sess("seq_tap_completed.session.json", 2, str(uuid.uuid4()))
    st, b, _ = call("POST", "/api/v1/sessions", s1, A)
    check("정상 완료(로봇 예시)", "201 저장+분석보류(성급한 터치)", f"{st} {b.get('delivery')} {b.get('analysis', {}).get('status')}",
          st == 201 and b["storage"]["durable"] and b["analysis"]["status"] == "held" and b["verification"]["status"] != "x", json.dumps(b.get("analysis", {}).get("hold_reasons")))
    first_body = b
    # 재전송: 같은 내용 → 기존 결과
    st, b, _ = call("POST", "/api/v1/sessions", s1, A)
    check("중복(같은 내용)", "200 duplicate=true", f"{st} dup={b.get('storage', {}).get('duplicate')}",
          st == 200 and b["storage"]["duplicate"] is True and b["storage"]["stored_at"] == first_body["storage"]["stored_at"])
    # 충돌: 같은 ID 다른 내용
    s1c = copy.deepcopy(s1); s1c["duration_ms"] += 1
    st, b, _ = call("POST", "/api/v1/sessions", s1c, A)
    check("충돌(다른 내용)", "409 session_content_conflict", f"{st} {b.get('error', {}).get('code')}", st == 409 and b["error"]["code"] == "session_content_conflict")
    # 다른 사용자 재전송
    st, b, _ = call("POST", "/api/v1/sessions", s1, B)
    check("다른 사용자(연결 없음)", "403 child_not_linked", f"{st} {b.get('error', {}).get('code')}", st == 403)

    # 2) 이탈
    s2 = sess("seq_tap_abandoned.session.json", 2, str(uuid.uuid4()))
    st, b, _ = call("POST", "/api/v1/sessions", s2, A)
    check("이탈(abandoned)", "201 저장+분석보류 abandoned", f"{st} {b.get('analysis', {}).get('hold_reasons')}",
          st == 201 and "abandoned" in b["analysis"]["hold_reasons"] and b["progress_metrics"]["status"] == "hold")

    # 3) 조기 종료 (① 연속 2문항 실패) - 예시를 가공
    s3 = sess("seq_tap_completed.session.json", 2, str(uuid.uuid4()))
    s3["stopped_early"] = True
    main_tr = [t for t in s3["trials"] if not t["is_practice"]][:5]
    s3["trials"] = [t for t in s3["trials"] if t["is_practice"]] + main_tr
    for t in main_tr[-2:]:
        t.update(is_correct_first=False, result="failed", wrong_count=1, error_type=["swap"])
    s3["level_result"].update(passed=False, finished=False, played_trials=5, first_try_acc=0.3, hint_used=any(t["hint_count"] for t in main_tr))
    s3["session_no_game"], s3["session_no_overall"] = 2, 2
    st, b, _ = call("POST", "/api/v1/sessions", s3, A)
    check("조기 종료(stopped_early)", "201 + stopped_early_kept 표시", f"{st} {b.get('flags')}", st == 201 and "stopped_early_kept" in b["flags"])

    # 4) 잘못된 구조
    bad = sess("seq_tap_completed.session.json", 2, str(uuid.uuid4())); bad.pop("trials")
    st, b, _ = call("POST", "/api/v1/sessions", bad, A)
    check("잘못된 구조(trials 없음)", "422 invalid_structure", f"{st} {b.get('error', {}).get('code')}", st == 422 and b["error"]["code"] == "invalid_structure")
    st, b, _ = call("POST", "/api/v1/sessions", None, A, raw=b"{not json")
    check("깨진 JSON", "400 invalid_json", f"{st} {b.get('error', {}).get('code')}", st == 400)

    # 5) 권한 부족
    st, b, _ = call("POST", "/api/v1/sessions", s1, None)
    check("로그인 없음", "401", str(st), st == 401)
    other = sess("seq_tap_completed.session.json", 2, str(uuid.uuid4())); other["child_id"] = "anon-test-777"
    st, b, _ = call("POST", "/api/v1/sessions", other, A)
    check("연결 안 된 아이", "403 child_not_linked", f"{st} {b.get('error', {}).get('code')}", st == 403)

    # 6) 늦은 순서 도착 (실행 번호 3 먼저, 2 나중에)
    c3 = sess("rule_shift_with_switches.session.json", 3, str(uuid.uuid4())); c3["session_no_game"], c3["session_no_overall"] = 6, 6
    c2 = sess("rule_shift_with_switches.session.json", 3, str(uuid.uuid4())); c2["session_no_game"], c2["session_no_overall"] = 5, 5
    st1, _, _ = call("POST", "/api/v1/sessions", c3, A)
    st2, b2, _ = call("POST", "/api/v1/sessions", c2, A)
    check("늦은 순서 도착", "둘 다 201, 나중 것에 arrived_out_of_order", f"{st1},{st2} {b2.get('flags')}", st1 == 201 and st2 == 201 and "arrived_out_of_order" in b2["flags"])

    # 7) 가입·피드·금지 항목
    signup = {"nickname": "테스트", "regionCode": "11", "childId": "anon-test-001", "childGrade": 2, "supportTags": ["a"], "consentSigned": True}
    st, b, _ = call("POST", "/api/v1/sessions", signup, A)
    check("가입 요청을 게임 경로로", "422 wrong_payload_type", f"{st} {b.get('error', {}).get('code')}", st == 422 and b["error"]["code"] == "wrong_payload_type")
    st, b, _ = call("POST", "/api/v1/sessions", {"cards": []}, A)
    check("피드 응답을 게임 경로로", "422 wrong_payload_type", f"{st} {b.get('error', {}).get('code')}", st == 422 and b["error"]["code"] == "wrong_payload_type")
    tagged = sess("seq_tap_completed.session.json", 2, str(uuid.uuid4())); tagged["supportTags"] = ["a"]
    st, b, _ = call("POST", "/api/v1/sessions", tagged, A)
    check("게임 기록에 supportTags 첨부", "422 forbidden_field", f"{st} {b.get('error', {}).get('code')}", st == 422 and b["error"]["code"] == "forbidden_field")

    # 8) CORS
    for origin, want in (("http://localhost:5500", True), ("http://127.0.0.1:5500", True), ("https://evil.example", False)):
        st, _, h = call("OPTIONS", "/api/v1/sessions", None, {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization,content-type"}, origin=origin)
        got = {k.lower(): v for k, v in h.items()}.get("access-control-allow-origin")
        check(f"CORS {origin}", "허용" if want else "차단", f"{st} allow-origin={got}", (got == origin) if want else (got is None))

    w = max(len(r[0]) for r in rows)
    print(f"{'검사':<{w}} | 기대 | 실측 | 결과")
    for r in rows:
        print(f"{r[0]:<{w}} | {r[1]} | {r[2]} | {r[3]}" + (f" | {r[4]}" if r[4] else ""))
    fails = [r for r in rows if r[3] != "통과"]
    print(f"\n합계 {len(rows)}건 중 통과 {len(rows) - len(fails)}, 실패 {len(fails)}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
