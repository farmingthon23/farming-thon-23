"""교체 가능한 경계(점수 계산기·저장소)와 개발용 메모리 구현.

- 16번: SupportProfileStore 를 암호화 저장소로 교체한다.
- 24번: SocialScoreCalculator 를 팀 산식에 연결한다.
- 아래 InMemory* 는 모의 시험용이다. 실제 DB 연결이 아니다.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Dict, Optional, Protocol, Tuple


# ---------- 사회보장 점수 계산 경계 ----------
@dataclass(frozen=True)
class SupportScoreInput:
    state: str                 # selected | none_selected
    codes: Tuple[str, ...]     # 승인된 코드(중복 제거)


@dataclass(frozen=True)
class ScoreResult:
    state: str                 # not_computed | computed
    value: Optional[float] = None


class SocialScoreCalculator(Protocol):
    def compute(self, data: SupportScoreInput) -> ScoreResult: ...


class NotComputedCalculator:
    """팀 산식이 정해지기 전 기본값. 점수를 만들지 않고 '미계산'으로 둔다."""

    def compute(self, data: SupportScoreInput) -> ScoreResult:
        return ScoreResult("not_computed", None)


# ---------- 보호자-자녀 연결 저장소 ----------
@dataclass(frozen=True)
class ChildLink:
    guardian_id: str
    child_id: str
    declared_grade: int            # 처음 연결할 때의 학년(원본). 나중 요청이 덮어쓰지 않는다.
    grade_conflict: bool = False   # 이후 요청의 학년이 원본과 달랐음 -> 학년 비교 보류


@dataclass(frozen=True)
class ClaimResult:
    status: str                    # created | existing | foreign
    link: Optional[ChildLink] = None


class ChildLinkStore(Protocol):
    def claim(self, guardian_id: str, child_id: str, grade: int) -> ClaimResult: ...


class InMemoryChildLinkStore:
    """검사와 저장을 한 번의 잠금 안에서 처리해 같은 연결이 두 번 생기지 않게 한다."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._by_child: Dict[str, ChildLink] = {}

    def claim(self, guardian_id: str, child_id: str, grade: int) -> ClaimResult:
        with self._lock:
            cur = self._by_child.get(child_id)
            if cur is None:  # 아직 아무도 연결하지 않은 자녀 ID (첫 연결 정책: 팀 확인 필요)
                link = ChildLink(guardian_id, child_id, grade)
                self._by_child[child_id] = link
                return ClaimResult("created", link)
            if cur.guardian_id != guardian_id:  # 다른 보호자 소속: 변경하지 않는다
                return ClaimResult("foreign", None)
            if cur.declared_grade != grade and not cur.grade_conflict:
                cur = ChildLink(cur.guardian_id, cur.child_id, cur.declared_grade, True)
                self._by_child[child_id] = cur  # 원본 학년은 그대로, 충돌 표시만
            return ClaimResult("existing", cur)

    def count(self) -> int:  # 시험용
        return len(self._by_child)


# ---------- 지원 항목 저장소 ----------
@dataclass(frozen=True)
class SupportProfile:
    codes: Tuple[str, ...]
    input_state: str
    score: ScoreResult


class SupportProfileStore(Protocol):
    def save(self, guardian_id: str, child_id: str, profile: SupportProfile) -> None: ...


class InMemorySupportProfileStore:
    """(보호자, 자녀)당 한 건만 유지(upsert). 평문 메모리 저장이라 시험 전용이다."""

    def __init__(self) -> None:
        self._data: Dict[Tuple[str, str], SupportProfile] = {}

    def save(self, guardian_id: str, child_id: str, profile: SupportProfile) -> None:
        self._data[(guardian_id, child_id)] = profile

    def get(self, guardian_id: str, child_id: str) -> Optional[SupportProfile]:  # 시험용
        return self._data.get((guardian_id, child_id))

    def count(self) -> int:  # 시험용
        return len(self._data)
