"""API 오류 형식을 하나로 통일한다.

모든 오류 응답: {"ok": false, "error": {"code", "message", "issues"?}}
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class ApiError(Exception):
    """상태 코드와 오류 코드를 함께 들고 다니는 예외."""

    def __init__(self, status: int, code: str, message: str,
                 issues: Optional[List[Dict[str, Any]]] = None,
                 headers: Optional[Dict[str, str]] = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.issues = issues
        self.headers = headers


def error_body(code: str, message: str, issues: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    err: Dict[str, Any] = {"code": code, "message": message}
    if issues:
        err["issues"] = issues
    return {"ok": False, "error": err}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError):
        return JSONResponse(error_body(exc.code, exc.message, exc.issues),
                            status_code=exc.status, headers=exc.headers)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException):
        code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
        return JSONResponse(error_body(code, "요청한 주소 또는 방식을 사용할 수 없습니다"),
                            status_code=exc.status_code, headers=getattr(exc, "headers", None))

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception):
        # 내부 오류 내용(요청 본문·토큰 등)은 응답과 로그에 싣지 않는다.
        return JSONResponse(error_body("internal_error", "서버 내부 오류가 발생했습니다"), status_code=500)
