"""설정값 모음.

환경변수에서 읽는다. 비밀값(JWT 비밀키 등)은 코드·로그·응답에 절대 넣지 않는다.
배포 주소처럼 아직 확인되지 않은 값은 설정값으로만 남겨 둔다.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List, Optional

# 개발 중 화면(python -m http.server 5500)에서 부르는 출처 (협업 가이드 기준)
DEFAULT_DEV_ORIGINS = ["http://localhost:5500", "http://127.0.0.1:5500"]


@dataclass(frozen=True)
class QualityThresholds:
    """판정 보류 조건 임계값 (어려움 판정 기준 명세 7장, 초안값).

    파일럿 분포를 본 뒤 조정하도록 한곳에 모아 둔다.
    """
    early_touch_ms: int = 150          # 이보다 빠른 터치는 성급한 터치
    early_touch_max_ratio: float = 0.20  # 성급한 터치 비율 상한
    no_response_max_ratio: float = 0.30  # timeout·skipped 비율 상한
    min_played_ratio: float = 0.80       # 기대 문항 대비 최소 문항 비율
    response_bias_low: float = 0.10      # sound_same '같아요' 선택 비율 하한
    response_bias_high: float = 0.90     # sound_same '같아요' 선택 비율 상한
    pass_acc: float = 0.80               # 클리어 기준 (게임 engine.js 의 PASS_ACC, 임시값)


@dataclass(frozen=True)
class Settings:
    app_env: str = "dev"                 # dev / prod
    auth_mode: str = "jwt"               # jwt / dev
    jwt_secret: Optional[str] = None     # AUTH_MODE=jwt 일 때 필요 (출력 금지)
    db_path: str = "./data/edu_bridge_dev.sqlite3"   # ":memory:" 이면 시험용 저장소
    cors_origins: List[str] = field(default_factory=list)
    analysis_entrypoint: Optional[str] = None        # "모듈:함수" (06~08번 연결)
    max_body_bytes: int = 2 * 1024 * 1024            # 한 판 JSON 최대 크기
    max_trials: int = 200
    seed_dev_data: bool = False                      # 개발용 보호자-자녀 연결 심기
    quality: QualityThresholds = field(default_factory=QualityThresholds)

    @property
    def storage_backend(self) -> str:
        return "sqlite_memory_test" if self.db_path == ":memory:" else "sqlite_dev_file"

    @property
    def storage_durable(self) -> bool:
        """디스크에 남는 저장소인가. 메모리 시험 저장소는 False."""
        return self.db_path != ":memory:"


def _split(value: Optional[str]) -> List[str]:
    return [v.strip() for v in (value or "").split(",") if v.strip()]


def build_cors_origins(deploy_origin: Optional[str], extra: List[str]) -> List[str]:
    """CORS 허용 출처 목록을 만든다. 와일드카드는 허용하지 않는다."""
    origins = list(DEFAULT_DEV_ORIGINS)
    for o in ([deploy_origin] if deploy_origin else []) + extra:
        o = o.strip().rstrip("/")
        if not o:
            continue
        if "*" in o:
            raise ValueError("CORS 출처에 와일드카드(*)는 쓸 수 없습니다: 정확한 출처만 적어 주세요")
        if o not in origins:
            origins.append(o)
    return origins


DEFAULT_ANALYSIS_ENTRYPOINT = "analysis03.adapter:analyze_session"   # step03 (06~07번) 분석


def _entrypoint(value: Optional[str]) -> Optional[str]:
    """비어 있으면 step03 분석을 쓴다. 끄려면 ANALYSIS_ENTRYPOINT=off."""
    v = (value or "").strip()
    if v.lower() in ("off", "none"):
        return None
    return v or DEFAULT_ANALYSIS_ENTRYPOINT


def load_settings(env: Optional[dict] = None) -> Settings:
    """환경변수에서 설정을 읽는다. 운영(prod)에서 개발용 인증은 거부한다."""
    e = os.environ if env is None else env
    app_env = (e.get("APP_ENV") or "dev").lower()
    auth_mode = (e.get("AUTH_MODE") or ("dev" if app_env == "dev" else "jwt")).lower()
    if auth_mode not in ("jwt", "dev"):
        raise ValueError("AUTH_MODE 는 jwt 또는 dev 여야 합니다")
    if auth_mode == "dev" and app_env != "dev":
        raise ValueError("개발용 인증(AUTH_MODE=dev)은 APP_ENV=dev 에서만 켤 수 있습니다")
    return Settings(
        app_env=app_env,
        auth_mode=auth_mode,
        jwt_secret=e.get("SUPABASE_JWT_SECRET") or None,
        db_path=e.get("EDU_DB_PATH") or "./data/edu_bridge_dev.sqlite3",
        cors_origins=build_cors_origins(e.get("DEPLOY_ORIGIN"), _split(e.get("CORS_EXTRA_ORIGINS"))),
        analysis_entrypoint=_entrypoint(e.get("ANALYSIS_ENTRYPOINT")),
        seed_dev_data=(app_env == "dev" and (e.get("SEED_DEV_DATA") or "") == "1"),
    )
