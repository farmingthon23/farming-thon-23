"""보호자 가입 요청 처리 (화면 → 서버, 여섯 항목).

요청: nickname, regionCode, childId, childGrade, supportTags, consentSigned
· supportTags 원본은 저장하지 않는다. 서버에서 점수를 계산해 암호화한 값만 저장한다.
· 산식이 없으면(PendingRule) 점수를 만들지 않고 '미산출'로 기록한다 (0점 대체 금지).
· 응답에는 두 점수·내부 분류·지원 선택값을 넣지 않는다.
· 가입(프로필·연결·점수)은 한 트랜잭션 — 암호화 실패 시 가입 전체가 롤백된다.
"""
import re

from .errors import NotAuthorizedError, ValidationFailed
from .score_rules import PendingRule
from .score_store import save_score

ALLOWED_KEYS = {"nickname", "regionCode", "childId", "childGrade", "supportTags", "consentSigned"}
TAG_RE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
REGION_RE = re.compile(r"^[a-z]+(-[a-z0-9]+)*$")
CHILD_RE = re.compile(r"^[A-Za-z0-9_-]{3,64}$")


def validate_signup(body):
    e = []
    if not isinstance(body, dict):
        raise ValidationFailed(["body: 객체여야 함"])
    extra = set(body) - ALLOWED_KEYS
    if extra:                                   # IQ·진단 같은 임의 필드가 끼어드는 것을 막는다
        e.append("허용되지 않은 필드: " + ",".join(sorted(extra)))
    for k in ALLOWED_KEYS:
        if k not in body:
            e.append(f"{k}: 필수")
    if e:
        raise ValidationFailed(e)
    if not (isinstance(body["nickname"], str) and 1 <= len(body["nickname"].strip()) <= 20):
        e.append("nickname: 1~20자")
    if not (isinstance(body["regionCode"], str) and REGION_RE.fullmatch(body["regionCode"])):
        e.append("regionCode: 형식 오류")
    if not (isinstance(body["childId"], str) and CHILD_RE.fullmatch(body["childId"])):
        e.append("childId: 형식 오류")
    g = body["childGrade"]
    if not (isinstance(g, int) and not isinstance(g, bool) and 1 <= g <= 3):
        e.append("childGrade: 1~3 정수")
    tags = body["supportTags"]
    if not (isinstance(tags, list) and len(tags) <= 20 and all(isinstance(t, str) and TAG_RE.match(t) for t in tags)
            and len(set(tags)) == len(tags)):
        e.append("supportTags: 중복 없는 태그 문자열 배열(최대 20)")
    if body["consentSigned"] is not True:
        e.append("consentSigned: 동의(true)가 있어야 저장됩니다")
    if e:
        raise ValidationFailed(e)
    return {"nickname": body["nickname"].strip(), "region_code": body["regionCode"],
            "child_id": body["childId"], "grade": g, "support_tags": tuple(body["supportTags"])}


def register_signup(conn, ring, *, guardian_user_id, body, rule=None):
    """가입 처리. 반환에는 점수·태그를 넣지 않는다."""
    if not guardian_user_id:
        raise NotAuthorizedError("인증이 필요합니다")
    v = validate_signup(body)
    rule = rule or PendingRule()
    with conn.transaction():
        conn.execute(
            """insert into eb_guardian_profiles(guardian_user_id, nickname, region_code, consent_signed)
               values (%s, %s, %s, true)
               on conflict (guardian_user_id) do update set
                 nickname = excluded.nickname, region_code = excluded.region_code, updated_at = now()""",
            (guardian_user_id, v["nickname"], v["region_code"]))
        owner = conn.execute("select guardian_user_id, revoked_at from eb_child_links where child_id=%s",
                             (v["child_id"],)).fetchone()
        if owner is None:
            # 가정: 15번에서 자녀 등록이 따로 없으면 가입 때 연결을 만든다. 15번 결과 확인 필요.
            conn.execute("insert into eb_child_links(child_id, guardian_user_id, grade) values (%s,%s,%s)",
                         (v["child_id"], guardian_user_id, v["grade"]))
        elif str(owner[0]) != str(guardian_user_id) or owner[1] is not None:
            raise NotAuthorizedError("접근할 수 없습니다")      # 다른 보호자의 자녀
        else:
            conn.execute("update eb_child_links set grade=%s where child_id=%s", (v["grade"], v["child_id"]))
        result = rule.compute(v["support_tags"])               # 태그는 여기서만 쓰고 저장하지 않는다
        save_score(conn, ring, guardian_user_id=guardian_user_id, child_id=v["child_id"], result=result)
    return {"registered": True, "childId": v["child_id"]}
