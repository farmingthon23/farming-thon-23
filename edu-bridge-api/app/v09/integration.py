"""Latest UI adapter. Local accounts are test-only; remote accounts require pre-provisioned Supabase identities."""
import re,secrets,time,hashlib,hmac,json
from fastapi import Request
from fastapi.responses import JSONResponse
from .storage import fail
from ..adapters.support import support_adapter

def digest(p,s): return hashlib.scrypt(p.encode(),salt=bytes.fromhex(s),n=16384,r=8,p=1).hex()
def install(app,db,roles,remote):
    attempts={}
    def throttle(req):
        k=req.client.host if req.client else 'unknown'; now=time.monotonic()
        for old in list(attempts):
            if not attempts[old] or now-attempts[old][-1]>=60: attempts.pop(old,None)
        if k not in attempts and len(attempts)>=10000: fail(429)
        a=attempts.setdefault(k,[]); a[:]=[t for t in a if now-t<60]
        if len(a)>=20: fail(429)
        a.append(now)
    def cookie(req,ident,role):
        old=req.cookies.get('bridge09'); db.sessions.pop(old,None); roles.pop(old,None)
        sid=secrets.token_urlsafe(32); db.sessions[sid]=(ident,time.time()+1800); roles[sid]=role
        r=JSONResponse({'ok':True}); r.set_cookie('bridge09',sid,httponly=True,samesite='strict',secure=remote,max_age=1800); return r
    @app.post('/api/v1/auth/parent-signup')
    def signup(req:Request,b:dict):
        with db.lock:
            throttle(req)
            if set(b)!={'nickname','region','childId','childName','childGrade','supportTags','consentSigned','email','password','childPin'}: fail(422)
            for k,n in [('nickname',20),('region',30),('childName',20),('email',254),('password',128),('childPin',12),('childId',20)]:
                if not isinstance(b[k],str) or len(b[k])>n: fail(422)
            email=b['email'].strip().lower(); child=b['childId'].strip().lower(); grade=b['childGrade']; tags=b['supportTags']
            if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or not 10<=len(b['password']) or not re.fullmatch(r'[0-9]{6,12}',b['childPin']) or not re.fullmatch(r'[a-z0-9-]{3,20}',child) or child=='demo-child' or not b['nickname'].strip() or not b['region'].strip() or type(grade)!=int or not 1<=grade<=3 or b['consentSigned'] is not True or not isinstance(tags,list) or any(not isinstance(t,str) or t not in ('edu-benefit','care-gap','mentoring') for t in tags): fail(422)
            if remote:
                # Email verification remains enforced by Supabase Auth settings.
                try:
                    auth=db.call('POST','/auth/v1/token?grant_type=password',json={'email':email,'password':b['password']})
                except Exception as exc:
                    if getattr(exc,'status_code',None)!=401: raise
                    auth=db.call('POST','/auth/v1/signup',json={'email':email,'password':b['password']})
                token=auth.get('access_token')
                if not token:
                    fail(409)  # verify email, then use signup again with verified credentials
                owner=db.call('GET','/auth/v1/user',token)['id']
                ident=(owner,token)
                existing=db.call('GET','/rest/v1/bridge09',token,params={'owner':'eq.'+owner,'select':'owner'})
                if not existing:
                    db.call('POST','/rest/v1/bridge09',service=True,json={'owner':owner,'child':child,'grade':grade})
                s=db.read(ident)
                if s.get('childPinHash') or s['child']!=child or s['grade']!=grade: fail(409)
            else:
                ek=db.local_email_key(email)
                if db.db.execute('select 1 from profiles where email_key=? or child=?',(ek,child)).fetchone(): fail(409)
                ident=(secrets.token_hex(16),None)
                s=dict(child=child,grade=grade,revision=0,consent=False,opt=False,score=None,history=[],plays=[],saved=[],queue=secrets.token_hex(16))
                salt=secrets.token_hex(16); s.update(parentSalt=salt,parentHash=digest(b['password'],salt))
            salt=secrets.token_hex(16)
            s.update(nickname=b['nickname'].strip(),region=b['region'].strip(),childName=b['childName'].strip(),consent=True,opt=False,consentSignedAt=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),supportTags=sorted(set(tags)),score=support_adapter(remote).score(tags),childPinSalt=salt,childPinHash=digest(b['childPin'],salt))
            if not remote:
                db.db.execute('insert into profiles values (?,?,?,?)',(ident[0],child,grade,ek))
                try: db.save(ident,s)
                except Exception:
                    db.db.rollback(); raise
            else: db.save(ident,s)
            return cookie(req,ident,'parent')
    @app.post('/api/v1/auth/parent-login')
    def parent_login(req:Request,b:dict):
        with db.lock:
            throttle(req)
            if set(b)!={'email','password'} or any(not isinstance(v,str) or len(v)>254 for v in b.values()): fail(422)
            if remote:
                sid=db.login(b); ident=db.verify(sid); db.sessions.pop(sid,None)
            else:
                row=db.db.execute('select owner from profiles where email_key=?',(db.local_email_key(b['email'].strip().lower()),)).fetchone()
                if not row: fail(401)
                ident=(row[0],None); s=db.read(ident)
                if not s.get('parentHash') or not hmac.compare_digest(digest(b['password'],s['parentSalt']),s['parentHash']): fail(401)
            return cookie(req,ident,'parent')
    @app.post('/api/v1/auth/child-login')
    def child_login(req:Request,b:dict):
        with db.lock:
            throttle(req)
            if set(b)!={'childId','pin'} or not isinstance(b['childId'],str) or len(b['childId'])>20 or not isinstance(b['pin'],str) or not re.fullmatch(r'[0-9]{6,12}',b['pin']): fail(422)
            if remote:
                child=b['childId'].strip().lower()
                if not re.fullmatch(r'[a-z0-9-]{3,20}',child): fail(401)
                rows=db.call('GET','/rest/v1/bridge09',service=True,params={'child':'eq.'+child,'select':'owner'})
                ident=(rows[0]['owner'],None) if len(rows)==1 else None
            else:
                row=db.db.execute('select owner from profiles where child=?',(b['childId'].strip().lower(),)).fetchone()
                ident=(row[0],None) if row else None
            if not ident: fail(401)
            s=db.read(ident)
            if not s['consent'] or not s.get('childPinSalt') or not s.get('childPinHash') or not hmac.compare_digest(digest(b['pin'],s['childPinSalt']),s['childPinHash']): fail(401)
            return cookie(req,ident,'child')
    @app.get('/api/v1/auth/session')
    def session(req:Request):
        with db.lock:
            sid=req.cookies.get('bridge09'); s=db.read(db.verify(sid)); role=roles.get(sid)
            if role not in ('parent','child'): fail()
            if role=='child' and not s['consent']: fail()
            out=dict(role=role,queue=s['queue'] if role=='child' else None,child=s['child'],grade=s['grade'],consent=s['consent'],runs=len(s['plays']),counts={g:sum(x['game_id']==g for x in s['plays']) for g in {x['game_id'] for x in s['plays']}})
            if role=='parent': out.update(nickname=s.get('nickname','보호자'),region=s.get('region',''),childName=s.get('childName',''),consentSignedAt=s.get('consentSignedAt'),hasSupportFilter=bool(s.get('supportTags')),opt=s['opt'],examples=bool(s['history']))
            return out
    @app.get('/api/v1/auth/saved')
    def saved(req:Request):
        sid=req.cookies.get('bridge09'); ident=db.verify(sid)
        if roles.get(sid)!='parent': fail()
        with db.lock:
            s=db.read(ident)
            return {'ids':s.get('resourceSaved',[]) if s['consent'] else []}
    @app.post('/api/v1/auth/saved')
    def toggle(req:Request,b:dict):
        sid=req.cookies.get('bridge09'); ident=db.verify(sid)
        if roles.get(sid)!='parent' or set(b)!={'id'} or not isinstance(b['id'],str) or not re.fullmatch(r'(map|sup):[^\x00-\x1f]{1,150}',b['id']): fail()
        with db.lock:
            s=db.read(ident)
            if not s['consent']: fail()
            ids=s.setdefault('resourceSaved',[]); k=b['id']
            if k in ids: ids.remove(k)
            elif len(ids)<500: ids.append(k)
            else: fail(409)
            db.save(ident,s); return {'ids':ids}
