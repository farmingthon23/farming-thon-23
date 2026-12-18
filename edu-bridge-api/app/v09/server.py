"""STEP 09 전용 실행 경로. 이전 고정 비율 라우터를 등록하지 않는다."""
import os,json,time,base64,hashlib
from contextlib import asynccontextmanager
from pathlib import Path
from datetime import datetime
from fastapi import FastAPI,Request,HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse,FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from cryptography.hazmat.primitives.asymmetric import rsa,padding
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from .constants import GAME_DOMAIN
from .storage import Store,fail
from .policy import catalog,rank,report,decide,facts
from .model_input import prepare
from .validation import validate_session,find_forbidden_keys
from .signup.parsing import parse_signup_payload,SignupError

ROOT=Path(__file__).resolve().parents[2]
WEB=ROOT.parent/'edu-bridge-web'
FIELDS={'nickname','regionCode','childId','childGrade','supportTags','consentSigned'}

def create(remote=False, final=False):
    @asynccontextmanager
    async def lifespan(app):
        app.state.active_lifespans=getattr(app.state,"active_lifespans",0)+1
        try: yield
        finally:
            app.state.active_lifespans-=1
            if not app.state.active_lifespans: app.state.store.close()
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None,lifespan=lifespan)
    origins=[x.strip() for x in os.getenv("CORS_ORIGINS","http://localhost:5500,http://127.0.0.1:5500").split(",") if x.strip() and x.strip()!="*"]
    db=app.state.store=Store(remote)
    roles={}
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    pub=base64.b64encode(key.public_key().public_bytes(serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo)).decode()

    @app.exception_handler(RequestValidationError)
    async def invalid(req, exc):
        # FastAPI 기본 응답의 입력값 반사를 막는다.
        return JSONResponse({'detail':'입력 형식을 확인하세요.'},422)

    @app.middleware('http')
    async def protect(req,call_next):
        try:
            if req.method=='POST' and (req.headers.get('origin') not in [None,str(req.base_url).rstrip('/'),*origins]
                    or (req.headers.get('sec-fetch-site') == 'cross-site' and req.headers.get('origin') not in origins)):
                return JSONResponse({},403)
            if req.method=='POST' and (req.headers.get('x-bridge')!='09' or
                    int(req.headers.get('content-length','0'))>512000):
                return JSONResponse({},403)
            if req.method=='POST' and len(await req.body())>512000: return JSONResponse({},413)
            res=await call_next(req)
        except Exception:
            res=JSONResponse({'detail':'서비스 연결을 확인하세요.'},503)
        res.headers.update({'Cache-Control':'private, no-store','Referrer-Policy':'no-referrer',
                            'Permissions-Policy':'camera=(), microphone=(), geolocation=(self)', 'X-Content-Type-Options':'nosniff','X-Frame-Options':'SAMEORIGIN'})
        return res

    app.add_middleware(CORSMiddleware,allow_origins=origins,allow_credentials=True,allow_methods=["GET","POST"],allow_headers=["Content-Type","X-Bridge"])

    if final:
        from .integration import install
        install(app,db,roles,remote)

    @app.get('/games09/{number}')
    def game(number:int,req:Request):
        if final: fail(404)
        from fastapi.responses import HTMLResponse
        with db.lock:
            sid=req.cookies.get('bridge09')
            s=db.read(db.verify(sid))
            if roles.get(sid)!='child': fail()
            if not s['consent'] or not 1<=number<=10: fail()
        gid=list(GAME_DOMAIN)[number-1]
        page=(WEB/'step09/game.html').read_text(encoding='utf-8')
        return HTMLResponse(page.replace('/g01/',f'/g{number:02}/').replace("'seq_tap'",repr(gid)))

    @app.get('/health')
    def health(): return {'status':'ok'}

    @app.get('/index.html')
    @app.get('/')
    def home():
        from fastapi.responses import HTMLResponse
        page=(WEB/'index.html').read_text(encoding='utf8')
        if final: return HTMLResponse(page.split('<footer class="st-dev">')[0]+'</body></html>')
        page=page.replace('./auth/child-login.html','/child-entry').replace('./auth/parent-login.html','/parent-entry')
        page=page.split('<footer class="st-dev">')[0]+'</body></html>'
        return HTMLResponse(page)

    @app.get('/parent-entry')
    def parent_entry():
        if final: fail(404)
        return FileResponse(WEB/'step09/index.html')

    @app.get('/child-entry')
    def child_entry():
        if final: fail(404)
        return FileResponse(WEB/'step09/child-entry.html')

    @app.get('/child/play/index.html')
    def child_play(req:Request):
        if final and req.query_params.get('demo')=='1': return FileResponse(WEB/'child/play/index.html')
        sid=req.cookies.get('bridge09')
        db.verify(sid)
        if roles.get(sid)!='child' or (final and not db.read(db.verify(sid))['consent']): fail()
        return FileResponse(WEB/'child/play/index.html')

    @app.get('/parent/feed/index.html')
    def parent_feed(req:Request):
        sid=req.cookies.get('bridge09')
        db.verify(sid)
        if roles.get(sid)!='parent': fail()
        return FileResponse(WEB/'parent/feed/index.html')

    @app.get('/api/v1/config')
    def config(): return {'USE_MOCK':not remote}

    @app.post('/api/v1/login')
    def login(req:Request,body:dict):
        if final: fail()
        with db.lock:
            old=req.cookies.get('bridge09')
            db.sessions.pop(old,None)
            roles.pop(old,None)
            sid=db.login(body)
            roles[sid]='parent'
        res=JSONResponse({'ok':True})
        res.set_cookie('bridge09',sid,httponly=True,samesite='strict',secure=remote,max_age=1800)
        return res

    @app.post('/api/v1/child-login')
    def child_login(req:Request,body:dict):
        if final or remote or set(body)!={'account'}: fail()
        with db.lock:
            old=req.cookies.get('bridge09')
            db.sessions.pop(old,None)
            roles.pop(old,None)
            sid=db.login(body)
            if not db.read(db.verify(sid))['consent']:
                db.sessions.pop(sid,None)
                fail()
            roles[sid]='child'
        res=JSONResponse({'ok':True})
        res.set_cookie('bridge09',sid,httponly=True,samesite='strict',max_age=1800)
        return res

    @app.post('/api/v1/logout')
    def logout(req:Request):
        with db.lock:
            sid=req.cookies.get('bridge09')
            db.sessions.pop(sid,None)
            roles.pop(sid,None)
        res=JSONResponse({'ok':True})
        res.delete_cookie('bridge09')
        return res

    @app.get('/api/v1/{name:path}')
    def get(name:str,req:Request):
        with db.lock:
            sid=req.cookies.get('bridge09')
            ident=db.verify(sid)
            s=db.read(ident)
            if req.query_params: fail()
            if roles.get(sid) not in ('parent','child'): fail()
            if roles.get(sid)=='child' and (name!='me' or not s['consent']): fail()
            if name=='me':
                if roles.get(sid)=='child':
                    return {**{k:s[k] for k in ('child','grade','consent','queue')},'public':pub,'runs':len(s['plays']),'counts':{g:sum(x['game_id']==g for x in s['plays']) for g in GAME_DOMAIN}}
                return {**{k:s[k] for k in ('child','grade','consent','opt','queue')},'public':pub,
                        'runs':len(s['plays']),
                        'counts':{g:sum(x['game_id']==g for x in s['plays']) for g in GAME_DOMAIN},
                        'examples':bool(s['history'])}
            if name=='feed/shortform':
                q=None
                if not remote and s['consent'] and s['opt'] and s['history']:
                    try:
                        q=decide(s['history'],s['score'],datetime.fromisoformat(s['history'][-1]['started_at']))
                    except Exception: q=None
                available=[c for c in catalog() if c['type']=='education' or s['consent'] and s['opt']]
                return {'cards':rank(available,q)}
            if not s['consent']: fail()
            if name=='care':
                return {'cards':[c for c in catalog() if c['id'] in s['saved'] and (s['opt'] or c['type']=='education')]}
            if name=='report':
                # 상담 권유 신호: 합성 시연 이력에서 반복 관찰(Q1·Q2)일 때만 True. 분류값(Q) 자체는 내보내지 않는다.
                q=None
                if not remote and s['history']:
                    try: q=decide(s['history'],s['score'],datetime.fromisoformat(s['history'][-1]['started_at']))
                    except Exception: q=None
                return {'play':report(s['plays']),'example':report(s['history']),
                        'consult':{'suggested':q in ('Q1','Q2'),'source':'example' if s['history'] else None}}
            fail(404)

    @app.post('/api/v1/{name:path}')
    def write(name:str,body:dict,req:Request):
        with db.lock:
            sid=req.cookies.get('bridge09')
            ident=db.verify(sid)
            s=db.read(ident)
            if req.query_params: fail()
            if roles.get(sid) not in ('parent','child'): fail()
            if roles.get(sid)=='child' and name!='sessions': fail()
            if final and name=='sessions' and roles.get(sid)!='child': fail()
            if name=='guardian/signup':
                if final: fail()
                try: form=parse_signup_payload(body)
                except SignupError: fail(422)
                if set(body)!=FIELDS or form.child_id!=s['child'] or form.child_grade!=s['grade'] or not form.consent_signed: fail()
                codes=set(form.support_codes)
                s.update(consent=True,opt=False,score=None if remote or not codes else
                    min(3,sum({'voucher':1,'care_gap':2}[k] for k in codes)))
            elif not s['consent']: fail()
            elif name=='withdraw':
                s.update(consent=False,opt=False,score=None,supportTags=[],history=[],plays=[],saved=[],resourceSaved=[],queue=os.urandom(16).hex())
            elif name=='preference':
                if set(body)!={'enabled'} or type(body['enabled']) is not bool: fail(422)
                s['opt']=body['enabled']
            elif name=='save':
                if body.get('id') not in {c['id'] for c in catalog() if s['opt'] or c['type']=='education'}: fail()
                if body['id'] not in s['saved']: s['saved'].append(body['id'])
            elif name=='example' and not remote:
                if final and s['grade']!=3: fail(422)
                s['history']=json.loads((ROOT/'tests/history09.json').read_text(encoding='utf8'))
                for item in s['history']: item['child_id']=s['child']
            elif name=='sessions':
                if 'wrapped' in body:
                    try:
                        aes=key.decrypt(base64.b64decode(body['wrapped']),padding.OAEP(
                            mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
                        body=json.loads(AESGCM(aes).decrypt(base64.b64decode(body['iv']),
                            base64.b64decode(body['data']),s['queue'].encode()))
                    except Exception: fail(422)
                if not isinstance(body,dict) or body.get('child_id')!=s['child'] or body.get('grade')!=s['grade']: fail()
                if 'synthetic' in body or body.get('app_version')!='0.1.0' or body.get('schema_version')!='0.2.0': fail(422)
                try:
                    if validate_session(body,s['grade'],100) or find_forbidden_keys(body): fail(422)
                    facts([body])
                    prepare(body)
                    json.dumps(body,allow_nan=False)
                except (ValueError,KeyError,TypeError,AttributeError,IndexError): fail(422)
                for item in s['plays']:
                    if item['session_id']==body['session_id']:
                        if item!=body: fail(409)
                        return {'accepted':True}
                if len(s['plays'])>=100: fail(409)
                s['plays'].append(body)
                db.save(ident,s)
                return {'accepted':True}
            else: fail()
            db.save(ident,s)
            return {'ok':True}

    @app.get('/parent/feed/{asset}')
    def asset(asset:str):
        if asset not in ('feed.css','reels.js','feed.js','queue.js','mock.json'): fail(404)
        return FileResponse(WEB/'parent/feed'/asset)

    if final:
        @app.get("/parent/map/kakao-config.js")
        def map_config():
            from fastapi.responses import Response
            value=os.getenv("KAKAO_JS_KEY", "")
            return Response("window.KAKAO_CONFIG="+json.dumps({"JS_KEY":value})+";", media_type="application/javascript")

        @app.get('/{path:path}')
        def latest_pages(path:str,req:Request):
            parts=path.split('/')
            if any(x in ('.','..') or x.startswith('.') for x in parts): fail(404)
            if path in ('manifest.json','sw.js','about.html'):
                return FileResponse(WEB/path)
            if not parts or parts[0] not in ('auth','child','parent','shared','data'): fail(404)
            public_pages={'parent/map/index.html','parent/support/index.html','parent/support/detail.html','parent/faq/index.html'}
            demo_game=(req.query_params.get('demo')=='1' and len(parts)==4 and parts[:2]==['child','games'] and parts[2] in {f'g{i:02}' for i in range(1,11)} and parts[3]=='index.html')
            if not demo_game and path not in public_pages and parts[0] in ('child','parent') and (path.endswith('.html') or path.endswith('/') or (WEB/path).is_dir()):
                sid=req.cookies.get('bridge09')
                db.verify(sid)
                if roles.get(sid)!=parts[0] or (parts[0]=='child' and not db.read(db.verify(sid))['consent']): fail()
            target=(WEB/path).resolve()
            if not target.is_relative_to(WEB.resolve()): fail(404)
            if target.is_dir(): target=target/'index.html'
            if not target.is_file() or target.suffix not in ('.html','.js','.css','.json','.png','.jpg','.jpeg','.svg','.mp3','.webp','.woff2','.wav','.gif','.ico'): fail(404)
            return FileResponse(target)
        return app
    for name in ['child/games','parent/feed/assets','step09','shared','parent/_shared']:
        app.mount('/'+name,StaticFiles(directory=WEB/name,html=True))
    @app.get("/child/play/{asset}")
    def child_asset(asset:str):
        if asset not in ("play.js","play.css"): fail(404)
        return FileResponse(WEB/"child/play"/asset)
    return app
