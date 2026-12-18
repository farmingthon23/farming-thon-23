"""사회보장 데이터 교체 경계. 미승인 운영 자료는 점수화하지 않는다."""
from typing import Protocol, Optional

class SupportAdapter(Protocol):
    def score(self, tags: list[str]) -> Optional[int]: ...

class SyntheticSupport:
    def score(self, tags):
        weights = {'edu-benefit':1,'care-gap':2,'mentoring':0}
        if not tags or any(t not in weights for t in tags): return None
        return sum(weights[t] for t in set(tags))

class UnconfiguredSupport:
    def score(self, tags):
        return None

def support_adapter(remote: bool) -> SupportAdapter:
    return UnconfiguredSupport() if remote else SyntheticSupport()
