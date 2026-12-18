"""edu-bridge-api 진입점.

실행(개발): uvicorn app.asgi:app --host 127.0.0.1 --port 8000  (app/asgi.py 참고)
"""
from __future__ import annotations

from typing import Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .analysis_hooks import load_pipeline
from .config import Settings, load_settings
from guardian_signup.router import build_router as build_guardian_router

from .errors import install_error_handlers
from .guardian import SIGNUP_PATH, build_signup_service
from .auth import authenticate
from .routers import sessions
from .store import SqliteStore

API_VERSION = "0.16.0"   # 14번(한 판 수신) + 15번(가입) + 16번(점수 암호화) + step03 분석 연결

# 개발용 시험 자료: 보호자 가입(15번) 구현 전이라 연결표를 직접 심는다. APP_ENV=dev + SEED_DEV_DATA=1 일 때만.
DEV_LINKS = [
    ("dev-guardian-a", "anon-test-001", 2),
    ("dev-guardian-a", "anon-test-002", 2),
    ("dev-guardian-a", "anon-test-003", 3),
    ("dev-guardian-b", "anon-test-009", 1),
]


def create_app(settings: Optional[Settings] = None, store=None, signup_service=None) -> FastAPI:
    settings = settings or load_settings()
    app = FastAPI(title="edu-bridge-api", version=API_VERSION,
                  docs_url="/docs" if settings.app_env == "dev" else None, redoc_url=None, openapi_url="/openapi.json" if settings.app_env == "dev" else None)
    app.state.settings = settings
    app.state.store = store or SqliteStore(settings.db_path)
    app.state.pipeline = load_pipeline(settings.analysis_entrypoint)

    if settings.seed_dev_data:
        for user_id, child_id, grade in DEV_LINKS:
            app.state.store.add_child_link(user_id, child_id, grade)

    # CORS: 팀 배포 주소(설정값)와 개발용 5500 포트만 허용한다. 와일드카드 없음.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        allow_credentials=False,
        max_age=600,
    )
    install_error_handlers(app)
    app.include_router(sessions.router)

    # 15번 보호자 가입: 인증은 게임 전송과 같은 방식(authenticate), 저장은 같은 DB
    def get_guardian_id(request: Request) -> str:
        return authenticate(request, settings).user_id

    app.state.signup = signup_service or build_signup_service(app.state.store)
    app.include_router(build_guardian_router(app.state.signup, get_guardian_id, SIGNUP_PATH))

    @app.get("/health")
    def health():
        ok = app.state.store.ping()
        body = {
            "status": "ok" if ok else "degraded",
            "service": "edu-bridge-api",
            "version": API_VERSION,
            "env": settings.app_env,
            "storage": {"backend": settings.storage_backend, "durable": settings.storage_durable, "ok": ok},
            "analysis_pipeline_connected": app.state.pipeline is not None,
        }
        return JSONResponse(body, status_code=200 if ok else 503)

    return app
