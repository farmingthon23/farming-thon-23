"""가입 처리 흐름: 인증 확인 -> 입력 검증 -> 동의 확인 -> 연결 -> 지원 항목 저장.

인증된 보호자 ID 는 이 함수 밖(기존 서버 인증)에서 받는다. childId 는 인증 수단이 아니다.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Iterable, Optional

from .parsing import SignupError, parse_signup_payload
from .ports import (
    ChildLinkStore,
    SocialScoreCalculator,
    NotComputedCalculator,
    SupportProfile,
    SupportProfileStore,
    SupportScoreInput,
)
from .support_tags import DEV_EXAMPLE_APPROVED_CODES

# 일반 로그에는 결과 코드만 남긴다. 태그·점수·아이디·별명은 쓰지 않는다.
log = logging.getLogger("guardian_signup")


@dataclass(frozen=True)
class GameIdentity:
    """게임 한 판 전송의 child_id / grade 에 연결할 값. 지원 항목·점수는 담지 않는다."""
    child_id: str
    grade: int
    grade_compare_hold: bool  # 학년 충돌 시 True: 학년 비교만 보류


@dataclass(frozen=True)
class SignupOutcome:
    status: str                # linked | already_linked
    identity: GameIdentity

    def public_response(self) -> dict:
        # 응답 필드는 팀 자료에 없어 최소값만 낸다(잠정). 점수·태그·학년 충돌 내용은 넣지 않는다.
        return {"status": self.status}


class GuardianSignupService:
    def __init__(
        self,
        link_store: ChildLinkStore,
        support_store: SupportProfileStore,
        calculator: Optional[SocialScoreCalculator] = None,
        approved_codes: Iterable[str] = DEV_EXAMPLE_APPROVED_CODES,
    ) -> None:
        self._links = link_store
        self._support = support_store
        self._calc = calculator or NotComputedCalculator()
        self._approved = frozenset(approved_codes)

    def handle(self, guardian_id: Optional[str], body: Any) -> SignupOutcome:
        if not guardian_id:                       # 인증 실패는 호출 쪽에서 401 로 처리
            raise SignupError("unauthenticated")
        req = parse_signup_payload(body, self._approved)

        # 가입 동의(필수). 전문 평가 결과나 숏폼 수신 동의와는 다른 값이다.
        if req.consent_signed is not True:
            log.info("signup_rejected reason=consent_required")
            raise SignupError("consent_required", "consentSigned")

        claim = self._links.claim(guardian_id, req.child_id, req.child_grade)
        if claim.status == "foreign":             # 다른 보호자 소속: 아무것도 바꾸지 않는다
            log.info("signup_rejected reason=child_not_allowed")
            raise SignupError("child_not_allowed", "childId")
        link = claim.link

        score = self._calc.compute(SupportScoreInput(req.support_state, req.support_codes))
        self._support.save(
            guardian_id, link.child_id, SupportProfile(req.support_codes, req.support_state, score)
        )
        status = "linked" if claim.status == "created" else "already_linked"
        log.info("signup_ok status=%s", status)
        return SignupOutcome(status, GameIdentity(link.child_id, link.declared_grade, link.grade_conflict))
