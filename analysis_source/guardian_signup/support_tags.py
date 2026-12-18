"""supportTags(보호자가 가입 때 고른 맞춤 지원 항목) 검증·정리.

- 이 값은 아동 AI 학습에 쓰지 않는다. 게임 기록과도 섞지 않는다.
- voucher / care_gap 은 '예시 코드'다. 실제 승인 코드 목록은 팀 합의 후 설정으로 주입한다.
- 입력 상태를 네 가지로 구분한다: 필드 누락 / 빈 배열 / 알 수 없는 코드 / 잘못된 타입.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Tuple

# ★ 개발용 예시 코드. 팀의 승인 코드 목록이 확정되면 설정으로 교체한다.
DEV_EXAMPLE_APPROVED_CODES = frozenset({"voucher", "care_gap"})

# 점수 계산 경계로 넘기는 상태 값
STATE_SELECTED = "selected"          # 승인된 코드가 1개 이상
STATE_NONE_SELECTED = "none_selected"  # 보호자가 빈 배열을 보냄(선택 없음)


class SupportTagsError(Exception):
    """supportTags 검증 실패. code 로 원인을 구분한다."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code  # missing_field | invalid_type | unknown_support_code


@dataclass(frozen=True)
class NormalizedSupportTags:
    """검증을 통과한 지원 항목. 원본 순서를 유지하고 중복은 한 번만 남긴다."""
    state: str
    codes: Tuple[str, ...]


_MISSING = object()


def normalize_support_tags(
    payload: dict, approved_codes: Iterable[str] = DEV_EXAMPLE_APPROVED_CODES
) -> NormalizedSupportTags:
    raw = payload.get("supportTags", _MISSING)  # 키 대소문자 그대로 조회
    if raw is _MISSING:
        raise SupportTagsError("missing_field")          # 필드 자체가 없음
    if not isinstance(raw, list):
        raise SupportTagsError("invalid_type")           # null·문자열·객체 등
    approved = frozenset(approved_codes)
    seen = []
    for item in raw:
        if not isinstance(item, str):
            raise SupportTagsError("invalid_type")       # 배열 안 요소가 문자열이 아님
        if item not in approved:                          # 대소문자·공백 보정 없이 정확히 일치
            raise SupportTagsError("unknown_support_code")
        if item not in seen:                              # 중복 선택은 한 번만 반영
            seen.append(item)
    if not seen:
        return NormalizedSupportTags(STATE_NONE_SELECTED, ())  # 빈 배열: 오류가 아니라 '선택 없음'
    return NormalizedSupportTags(STATE_SELECTED, tuple(seen))
