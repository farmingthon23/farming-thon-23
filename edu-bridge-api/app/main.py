"""FastAPI 최소 앱: CORS + /health 만 제공."""
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv 미설치 시에도 기동 가능
    pass

DEFAULT_ORIGINS = "http://localhost:5500,http://127.0.0.1:5500"
origins = [o.strip() for o in os.getenv("CORS_ORIGINS", DEFAULT_ORIGINS).split(",") if o.strip()]

app = FastAPI(title="edu-bridge-api")

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}

# STEP 07 방식 B 연결
from .api.feed import router as feed_router
app.include_router(feed_router)
