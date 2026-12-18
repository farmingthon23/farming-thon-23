# edu-bridge-api

FastAPI + Supabase 백엔드 뼈대입니다. 추후 별도 저장소로 분리할 수 있도록 `edu-bridge-web/`과 독립적으로 구성했습니다.

## 폴더 구조

```
edu-bridge-api/
├─ app/
│  ├─ main.py        # FastAPI 앱 (CORS, /health)
│  ├─ adapters/      # 외부 서비스 연동 계층 (예정)
│  ├─ strategies/    # 교체 가능한 로직 계층 (예정)
│  └─ api/           # 라우터 계층 (예정)
├─ supabase/         # 마이그레이션·시드 (예정)
├─ .env.example
└─ requirements.txt
```

## 실행

```bash
cd edu-bridge-api
python -m venv .venv
# Windows: .venv\Scripts\activate   /  macOS·Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # 값 채우기 (커밋 금지)
uvicorn app.main:app --reload --port 8000
```

- 헬스 체크: http://localhost:8000/health
- API 문서: http://localhost:8000/docs

## 주의

- `.env`와 실제 키(특히 `SUPABASE_SERVICE_ROLE_KEY`)는 절대 커밋하지 않습니다.
- 프론트엔드(GitHub Pages)에는 `SERVICE_ROLE` 키를 절대 넣지 않습니다.
- 배포 시 `CORS_ORIGINS`에 GitHub Pages 출처(`https://<user>.github.io`)를 추가하세요.
