"""로그인 주체 확인.

- AUTH_MODE=jwt : Authorization: Bearer <Supabase JWT>  (HS256 비밀키로 서명 검증)
- AUTH_MODE=dev : Authorization: Bearer dev:<사용자id>   (APP_ENV=dev 에서만, 개발·시험 전용)

주의: 팀의 실제 로그인 방식(Supabase 비대칭 키 JWKS 여부, 아이 로그인 토큰 모양)은
아직 확인하지 못했다. 그래서 '누구인가(user_id)'만 뽑고, 자녀와의 관계는
서버 DB(ChildLinkRepo)에서 확인한다. 토큰 값은 로그·응답에 남기지 않는다.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

import jwt
from fastapi import Request

from .config import Settings
from .errors import ApiError

_DEV_USER = re.compile(r"^dev:([A-Za-z0-9_-]{1,64})$")


@dataclass(frozen=True)
class Principal:
    """요청을 보낸 로그인 주체."""
    user_id: str
    role: Optional[str] = None        # 'guardian' 등 (토큰에 있을 때만)


def _unauthorized(message: str = "로그인이 필요합니다") -> ApiError:
    return ApiError(401, "unauthorized", message, headers={"WWW-Authenticate": "Bearer"})


def authenticate(request: Request, settings: Settings) -> Principal:
    header = request.headers.get("authorization") or ""
    parts = header.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise _unauthorized()
    token = parts[1].strip()

    if settings.auth_mode == "dev":
        m = _DEV_USER.match(token)
        if not m:
            raise _unauthorized("개발용 토큰 형식이 올바르지 않습니다")
        return Principal(user_id=m.group(1))

    # jwt 모드
    if not settings.jwt_secret:
        # 설정이 빠진 상태에서 통과시키지 않는다.
        raise ApiError(503, "auth_not_configured", "인증 설정이 완료되지 않았습니다")
    try:
        claims = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"],
                            audience="authenticated", options={"require": ["sub", "exp"]})
    except jwt.PyJWTError:
        raise _unauthorized("로그인 정보가 올바르지 않거나 만료되었습니다")
    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub:
        raise _unauthorized()
    role = claims.get("app_role") or claims.get("role")
    return Principal(user_id=sub, role=role if isinstance(role, str) else None)
