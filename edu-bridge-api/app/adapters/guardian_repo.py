"""인증 및 소유권 확인을 마친 서버 저장소만 교체 주입한다."""
from dataclasses import dataclass
from fastapi import HTTPException, Request

@dataclass(frozen=True)
class Context:
    consent: bool
    support_filter: bool
    sample: dict | None = None
    demo_ratio: float | None = None


def authorized_context(request: Request) -> Context:
    # 팀 로그인과 자녀 연결표가 없어서 기본 거부. 브라우저의 ID나 동의값을 신뢰하지 않는다.
    raise HTTPException(401, '로그인 연동이 필요합니다.')
