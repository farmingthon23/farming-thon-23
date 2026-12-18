"""FastAPI 연결부. 주소와 인증 의존성은 팀 합의 전이라 호출하는 쪽에서 주입한다.

기존 서버의 인증 의존성(로그인한 보호자 ID 반환)이 확인되면 get_guardian_id 에 그대로 넣는다.
"""
from __future__ import annotations

from typing import Callable

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .parsing import SignupError
from .service import GuardianSignupService

# 오류 코드 -> HTTP 상태 (잠정: 팀 정책 확인 필요)
_STATUS = {
    "invalid_body": 400,
    "unauthenticated": 401,
    "child_not_allowed": 403,
}


def build_router(
    service: GuardianSignupService,
    get_guardian_id: Callable,
    path: str = "/guardian/signup",  # 잠정 주소. 합의 전.
) -> APIRouter:
    router = APIRouter()

    @router.post(path)
    async def signup(request: Request, guardian_id=Depends(get_guardian_id)):
        try:
            body = await request.json()  # pydantic 자동 변환을 피해 JSON 타입을 그대로 검사
        except Exception:
            return JSONResponse({"error": "invalid_body"}, status_code=400)
        try:
            outcome = service.handle(guardian_id, body)
        except SignupError as e:
            payload = {"error": e.code}
            if e.field:
                payload["field"] = e.field  # 값은 담지 않고 필드 이름만
            return JSONResponse(payload, status_code=_STATUS.get(e.code, 422))
        return outcome.public_response()

    return router
