"""가입 요청 JSON 6개 항목 검증. 키 이름·대소문자·JSON 타입을 그대로 보존한다.

nickname·regionCode·childId: 문자열 / childGrade: 정수 1~3 / supportTags: 문자열 배열 /
consentSigned: JSON 불리언. 문자열 "false"·"true", 숫자 0/1 은 불리언으로 바꾸지 않고 거부한다.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Tuple

from .support_tags import (
    DEV_EXAMPLE_APPROVED_CODES,
    SupportTagsError,
    normalize_support_tags,
)

GRADE_MIN, GRADE_MAX = 1, 3  # 초1~3


class SignupError(Exception):
    """가입 요청을 처리할 수 없음. code/field 만 밖으로 낸다(값 자체는 담지 않는다)."""

    def __init__(self, code: str, field: str = ""):
        super().__init__(code)
        self.code = code
        self.field = field


@dataclass(frozen=True)
class SignupRequest:
    nickname: str
    region_code: str
    child_id: str
    child_grade: int
    support_state: str
    support_codes: Tuple[str, ...]  # 승인 코드로 정리된 값. 응답·로그에 내보내지 않는다.
    consent_signed: bool


def _require_str(body: dict, key: str) -> str:
    if key not in body:
        raise SignupError("missing_field", key)
    v = body[key]
    if not isinstance(v, str) or not v.strip():
        raise SignupError("invalid_type", key)
    return v


def parse_signup_payload(
    body: Any, approved_codes: Iterable[str] = DEV_EXAMPLE_APPROVED_CODES
) -> SignupRequest:
    if not isinstance(body, dict):
        raise SignupError("invalid_body")
    nickname = _require_str(body, "nickname")
    region_code = _require_str(body, "regionCode")
    child_id = _require_str(body, "childId")

    # childGrade: bool 은 int 의 하위 타입이라 따로 막는다. 3.0 · "3" 도 거부.
    if "childGrade" not in body:
        raise SignupError("missing_field", "childGrade")
    g = body["childGrade"]
    if isinstance(g, bool) or not isinstance(g, int):
        raise SignupError("invalid_type", "childGrade")
    if not GRADE_MIN <= g <= GRADE_MAX:
        raise SignupError("out_of_range", "childGrade")

    try:
        tags = normalize_support_tags(body, approved_codes)
    except SupportTagsError as e:
        raise SignupError(e.code, "supportTags")

    # consentSigned: 정확히 JSON 불리언만 허용 (True/False)
    if "consentSigned" not in body:
        raise SignupError("missing_field", "consentSigned")
    c = body["consentSigned"]
    if not isinstance(c, bool):
        raise SignupError("invalid_type", "consentSigned")

    return SignupRequest(nickname, region_code, child_id, g, tags.state, tags.codes, c)
