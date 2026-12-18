"""15번(보호자 가입) + 16번(점수 암호화)을 서버 저장소에 연결한다.

- guardian_signup/ (15번) 의 검증·흐름을 그대로 쓰고, 저장소만 SqliteStore 로 바꿔 끼운다.
- 점수 산식이 없으면(기본) 점수를 만들지 않고 '미산출(pending_rule)' 상태만 기록한다. 0점으로 대체하지 않는다.
- 산식이 점수를 내면 edu_api16.score_crypto 로 AES-256-GCM 암호화해 저장한다. 키는 환경변수에서만 읽는다
  (EDU_SCORE_KEYS, EDU_SCORE_ACTIVE_KEY). 키가 없으면 가입 전체가 취소된다.
- supportTags 원본은 저장하지 않는다 (16번 정책). 15번 메모리 구현과 달리 코드 목록은 남지 않는다.
- 연결·프로필·점수는 한 트랜잭션이다.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Callable, Optional

from edu_api16.errors import KeyUnavailableError
from edu_api16.score_crypto import KeyRing, encrypt_score
from guardian_signup.ports import (
    ChildLink,
    ClaimResult,
    NotComputedCalculator,
    SocialScoreCalculator,
    SupportProfile,
)
from guardian_signup.service import GuardianSignupService, SignupOutcome

from .errors import ApiError
from .store import SqliteStore, StoreError

SIGNUP_PATH = "/api/v1/guardian/signup"      # 잠정 주소 (팀 합의 전)
DEFAULT_RULE_VERSION = "rule-pending"


class SqliteChildLinkStore:
    def __init__(self, store: SqliteStore) -> None:
        self._store = store

    def claim(self, guardian_id: str, child_id: str, grade: int) -> ClaimResult:
        r = self._store.claim_child(guardian_id, child_id, grade)
        if r["status"] == "foreign":
            return ClaimResult("foreign", None)
        return ClaimResult(r["status"], ChildLink(guardian_id, child_id, r["grade"], r["grade_conflict"]))


class EncryptedSupportProfileStore:
    """지원 항목 결과를 저장한다. 점수는 암호문으로만, 원본 코드는 저장하지 않는다."""

    def __init__(self, store: SqliteStore, ring_loader: Callable[[], KeyRing] = KeyRing.from_env,
                 rule_version: str = DEFAULT_RULE_VERSION) -> None:
        self._store = store
        self._ring_loader = ring_loader
        self._rule_version = rule_version

    def save(self, guardian_id: str, child_id: str, profile: SupportProfile) -> None:
        score = profile.score
        if score.state == "computed" and score.value is not None:
            try:
                enc = encrypt_score(self._ring_loader(), Decimal(str(score.value)), child_id=child_id,
                                    guardian_user_id=guardian_id, rule_version=self._rule_version)
            except KeyUnavailableError:
                # 암호화하지 못하면 평문으로 저장하지 않고 가입 전체를 취소한다 (트랜잭션 롤백)
                raise ApiError(503, "score_key_unavailable", "점수 암호화 설정이 완료되지 않았습니다")
            self._store.save_support_score(
                child_id=child_id, guardian_user_id=guardian_id, input_state=profile.input_state,
                status="computed", score_ct=enc.ciphertext, score_nonce=enc.nonce,
                key_version=enc.key_version, rule_version=self._rule_version)
        else:
            self._store.save_support_score(
                child_id=child_id, guardian_user_id=guardian_id, input_state=profile.input_state,
                status="pending_rule", rule_version=None)


class AtomicSignup:
    """15번 서비스를 한 저장 트랜잭션 안에서 실행하고, 별명·지역 프로필도 같이 저장한다."""

    def __init__(self, store: SqliteStore, service: GuardianSignupService) -> None:
        self._store = store
        self._service = service

    def handle(self, guardian_id: Optional[str], body) -> SignupOutcome:
        try:
            with self._store.transaction():
                outcome = self._service.handle(guardian_id, body)
                # 서비스가 통과시킨 요청이므로 별명·지역은 문자열이다 (parsing 에서 검증됨)
                self._store.upsert_guardian_profile(guardian_id, body["nickname"].strip(), body["regionCode"])
                return outcome
        except StoreError:
            raise ApiError(503, "storage_unavailable", "저장하지 못했습니다. 잠시 뒤 다시 보내 주세요")


def build_signup_service(store: SqliteStore, calculator: Optional[SocialScoreCalculator] = None,
                         ring_loader: Callable[[], KeyRing] = KeyRing.from_env) -> AtomicSignup:
    service = GuardianSignupService(SqliteChildLinkStore(store), EncryptedSupportProfileStore(store, ring_loader),
                                    calculator or NotComputedCalculator())
    return AtomicSignup(store, service)
