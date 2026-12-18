"""합성 시연만 로컬에서 실행. 팀 앱의 인증 설정을 변경하지 않는다."""
import argparse
import json
from pathlib import Path
import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from app.api.feed import router
from app.adapters.guardian_repo import Context, authorized_context

ROOT = Path(__file__).resolve().parent

def create_demo(ratio=None, automatic=False):
    sample = json.loads((ROOT/'tests/sample.json').read_text(encoding='utf-8'))
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.dependency_overrides[authorized_context] = lambda: Context(True, True, sample, ratio)
    if automatic:
        from datetime import datetime, timedelta
        from copy import deepcopy
        from app.adapters.demo_repo import DemoRepo
        from app.strategies.step08_policy import classify
        from fastapi import Response
        repo=DemoRepo(); second=deepcopy(sample)
        start=datetime.fromisoformat(sample['started_at']); now=start+timedelta(days=1)
        second.update(session_id='demo-second',session_no_game=2,session_no_overall=2,started_at=now.isoformat())
        repo.put('demo-parent',sample['child_id'],True,True,2,[sample,second])
        app.state.demo_repo=repo
        @app.get('/api/v1/feed/shortform')
        def auto_feed(response: Response):
            response.headers['Cache-Control']='private, no-store'
            data=repo.get('demo-parent',sample['child_id'])
            mode=classify(data[1],data[0],now) if data else None
            return dict(guideRatio={'Q1':.30,'Q2':.25}.get(mode),weights={},minGuideGap=2)
    else:
        app.include_router(router)
    # 정적 경로는 웹 폴더로 제한해 모델과 파이썬 파일을 노출하지 않는다.
    app.mount('/', StaticFiles(directory=ROOT.parent/'edu-bridge-web', html=True))
    return app

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--ratio', type=float, choices=[.25,.30])
    parser.add_argument('--automatic', action='store_true')
    args = parser.parse_args()
    print('http://127.0.0.1:8017/parent/feed/?step07=1', flush=True)
    uvicorn.run(create_demo(args.ratio,args.automatic), host='127.0.0.1', port=8017, access_log=False)
