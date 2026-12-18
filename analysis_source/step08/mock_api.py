"""팀 주소 미확정: 별도 합성 API 시험용. 운영 앱에는 등록하지 않는다."""
from fastapi import FastAPI, Request, HTTPException
from .service import feed_for

def create_mock_app(store, authenticate_guardian, catalog, region_for, mode_for, consent_for):
    app=FastAPI()
    @app.get('/demo/feed/{child_id}')
    def feed(child_id:str, request:Request):
        guardian=authenticate_guardian(request)
        if not guardian: raise HTTPException(401)
        if not store.get_child_link(guardian,child_id): raise HTTPException(403)
        return feed_for(store,guardian,child_id,catalog,region_for(guardian),mode_for(guardian,child_id),consent_for(guardian,child_id))
    return app
