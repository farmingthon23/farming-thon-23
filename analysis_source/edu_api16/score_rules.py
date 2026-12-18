"""사회보장 점수 산식 자리 (24번에서 실제 산식을 꽂는다).

태그별 점수표·결합식은 제공된 자료에 없어서 값을 임의로 정하지 않는다.
기본 규칙(PendingRule)은 '미산출(pending_rule)'만 돌려주고 점수를 만들지 않는다.
저장·조회(score_store.py)는 이 규칙과 분리되어 있어, 24번은 SocialScoreRule 을 구현해 넘기기만 하면 된다.
"""
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional, Protocol, Tuple

VALID_STATUS = ("computed", "pending_rule", "insufficient_input", "error")


@dataclass(frozen=True)
class ScoreResult:
    status: str                       # computed / pending_rule / insufficient_input / error
    score: Optional[Decimal] = None   # computed 일 때만 값이 있다
    rule_version: Optional[str] = None

    def __post_init__(self):
        if self.status not in VALID_STATUS:
            raise ValueError("알 수 없는 산출 상태")
        if self.status == "computed" and (self.score is None or not self.rule_version):
            raise ValueError("computed 에는 score 와 rule_version 이 필요합니다")
        if self.status != "computed" and self.score is not None:
            raise ValueError("computed 가 아니면 score 를 넣을 수 없습니다 (0점 대체 금지)")


class SocialScoreRule(Protocol):
    def compute(self, support_tags: Tuple[str, ...]) -> ScoreResult: ...


class PendingRule:
    """산식 미확정 상태. 항상 pending_rule 을 돌려준다."""

    def compute(self, support_tags):
        return ScoreResult(status="pending_rule")
