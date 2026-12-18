"""15번 시험: 모의 요청 + 입력 처리 함수. 실제 DB·실제 인증 연동이 아니다."""
import copy
import json
import logging
import os
import sys

import pytest
from fastapi import FastAPI, Header, HTTPException
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from guardian_signup.parsing import SignupError, parse_signup_payload
from guardian_signup.ports import (
    InMemoryChildLinkStore, InMemorySupportProfileStore, ScoreResult,
)
from guardian_signup.router import build_router
from guardian_signup.service import GuardianSignupService

OK = {"nickname": "하늘맘", "regionCode": "seoul-gangnam", "childId": "haneul01",
      "childGrade": 3, "supportTags": ["voucher", "care_gap"], "consentSigned": True}
FAKE_SCORE = 0.123456  # 개발용 가짜 값. 응답·로그에 나오면 안 된다.


class FakeCalc:
    def compute(self, data):
        return ScoreResult("computed", FAKE_SCORE)


def make(calc=None):
    links, sup = InMemoryChildLinkStore(), InMemorySupportProfileStore()
    svc = GuardianSignupService(links, sup, calc)

    def auth(x_dev_guardian: str = Header(default=None)):  # 시험용 가짜 인증
        if not x_dev_guardian:
            raise HTTPException(status_code=401, detail="unauthenticated")
        return x_dev_guardian

    app = FastAPI()
    app.include_router(build_router(svc, auth))
    return TestClient(app), links, sup


def post(c, body, who="g1", raw=None):
    h = {"X-Dev-Guardian": who} if who else {}
    if raw is not None:
        return c.post("/guardian/signup", content=raw, headers={**h, "content-type": "application/json"})
    return c.post("/guardian/signup", json=body, headers=h)


def variant(**kw):
    b = copy.deepcopy(OK)
    for k, v in kw.items():
        if v == "__DEL__":
            b.pop(k)
        else:
            b[k] = v
    return b


def test_normal_signup():
    c, links, sup = make()
    r = post(c, OK)
    assert r.status_code == 200 and r.json() == {"status": "linked"}
    assert links.count() == 1
    assert sup.get("g1", "haneul01").codes == ("voucher", "care_gap")


def test_duplicate_request_is_idempotent():
    c, links, sup = make()
    assert post(c, OK).json() == {"status": "linked"}
    assert post(c, OK).json() == {"status": "already_linked"}
    assert links.count() == 1 and sup.count() == 1


def test_other_guardian_child_id_rejected_and_not_changed():
    c, links, sup = make()
    post(c, OK, who="g1")
    r = post(c, variant(supportTags=[]), who="g2")
    assert r.status_code == 403 and r.json()["error"] == "child_not_allowed"
    assert links.count() == 1
    assert sup.get("g2", "haneul01") is None
    assert sup.get("g1", "haneul01").codes == ("voucher", "care_gap")  # 원래 소속 그대로


def test_no_auth_is_401():
    c, links, _ = make()
    assert post(c, OK, who=None).status_code == 401
    assert links.count() == 0


@pytest.mark.parametrize("g", [0, 4, -1])
def test_grade_out_of_range(g):
    c, links, _ = make()
    r = post(c, variant(childGrade=g))
    assert r.status_code == 422 and r.json() == {"error": "out_of_range", "field": "childGrade"}
    assert links.count() == 0


@pytest.mark.parametrize("g", ["3", 3.0, True, None, [3]])
def test_grade_wrong_type(g):
    c, _, _ = make()
    r = post(c, variant(childGrade=g))
    assert r.status_code == 422 and r.json()["error"] == "invalid_type"


def test_grade_missing_and_key_case_preserved():
    c, _, _ = make()
    assert post(c, variant(childGrade="__DEL__")).json()["error"] == "missing_field"
    b = variant(childId="__DEL__"); b["childid"] = "haneul01"  # 대소문자 다른 키는 인정하지 않는다
    assert post(c, b).json() == {"error": "missing_field", "field": "childId"}


def test_grade_conflict_keeps_original_and_holds_compare():
    links, sup = InMemoryChildLinkStore(), InMemorySupportProfileStore()
    svc = GuardianSignupService(links, sup)
    first = svc.handle("g1", OK)
    second = svc.handle("g1", variant(childGrade=2))
    assert first.identity.grade == 3 and not first.identity.grade_compare_hold
    assert second.identity.grade == 3 and second.identity.grade_compare_hold  # 원본 3 보존
    assert second.public_response() == {"status": "already_linked"}  # 충돌 내용 비공개
    assert links.count() == 1


def test_game_identity_links_child_id_and_grade_only():
    svc = GuardianSignupService(InMemoryChildLinkStore(), InMemorySupportProfileStore(), FakeCalc())
    ident = svc.handle("g1", OK).identity
    assert (ident.child_id, ident.grade) == ("haneul01", 3)
    assert set(vars(ident)) == {"child_id", "grade", "grade_compare_hold"}  # 지원 항목·점수 없음


def test_support_tags_duplicate_counted_once():
    c, _, sup = make()
    assert post(c, variant(supportTags=["voucher", "voucher", "care_gap", "voucher"])).status_code == 200
    assert sup.get("g1", "haneul01").codes == ("voucher", "care_gap")


def test_support_tags_empty_is_none_selected_not_error():
    c, _, sup = make()
    assert post(c, variant(supportTags=[])).status_code == 200
    p = sup.get("g1", "haneul01")
    assert p.codes == () and p.input_state == "none_selected"
    assert p.score.state == "not_computed" and p.score.value is None  # 점수를 만들지 않음


def test_support_tags_missing_vs_empty_vs_unknown_vs_type():
    c, _, _ = make()
    assert post(c, variant(supportTags="__DEL__")).json() == {"error": "missing_field", "field": "supportTags"}
    assert post(c, variant(supportTags=["unknown_x"])).json()["error"] == "unknown_support_code"
    assert post(c, variant(supportTags=["Voucher"])).json()["error"] == "unknown_support_code"  # 보정 없음
    for bad in ["voucher", None, {"a": 1}, [1], [None], ["voucher", ["x"]]]:
        assert post(c, variant(supportTags=bad)).json()["error"] == "invalid_type"


def test_consent_false_rejected_nothing_stored():
    c, links, sup = make()
    r = post(c, variant(consentSigned=False))
    assert r.status_code == 422 and r.json() == {"error": "consent_required", "field": "consentSigned"}
    assert links.count() == 0 and sup.count() == 0


@pytest.mark.parametrize("v", ["false", "true", "False", 0, 1, None])
def test_consent_non_boolean_never_coerced(v):
    c, links, _ = make()
    r = post(c, variant(consentSigned=v))
    assert r.status_code == 422 and r.json() == {"error": "invalid_type", "field": "consentSigned"}
    assert links.count() == 0


def test_bad_bodies():
    c, _, _ = make()
    assert post(c, None, raw="not json").status_code == 400
    assert post(c, None, raw="[1,2]").status_code == 400
    assert post(c, variant(nickname="")).json()["error"] == "invalid_type"


def test_score_and_tags_never_in_response_or_logs(caplog):
    c, _, sup = make(FakeCalc())
    with caplog.at_level(logging.DEBUG):
        r = post(c, OK)
        post(c, variant(consentSigned=False))
        post(c, OK, who="g2")
    text = r.text + caplog.text
    for secret in ["0.1234", "voucher", "care_gap", "score", "haneul01", "하늘맘"]:
        assert secret not in text
    assert sup.get("g1", "haneul01").score.value == FAKE_SCORE  # 저장소에는 들어감(16번에서 암호화)


def test_approved_codes_are_configurable():
    svc = GuardianSignupService(InMemoryChildLinkStore(), InMemorySupportProfileStore(), approved_codes={"x1"})
    with pytest.raises(SignupError) as e:
        svc.handle("g1", OK)
    assert e.value.code == "unknown_support_code"
    assert svc.handle("g1", variant(supportTags=["x1"])).status == "linked"


def test_parse_function_directly():
    r = parse_signup_payload(OK)
    assert (r.child_id, r.child_grade, r.consent_signed, r.support_codes) == ("haneul01", 3, True, ("voucher", "care_gap"))
