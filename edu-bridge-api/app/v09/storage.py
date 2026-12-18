"""합성 시연은 SQLite, 승인된 개발 프로젝트는 Supabase Auth와 RLS를 사용한다."""
import os, sqlite3, json, base64, secrets, re, time, threading
import httpx
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import HTTPException

def fail(code=403):
    raise HTTPException(code,'요청을 처리할 수 없습니다.')

class Store:
    def __init__(self, remote=False):
        self.remote=remote
        self.lock=threading.RLock()
        self.sessions={}
        self.local_profiles={}
        if remote:
            self.url=os.environ['STEP09_URL'].rstrip('/')
            if not re.fullmatch(r'https://[a-z0-9]+\.supabase\.co',self.url): raise ValueError('project URL')
            self.anon=os.environ['STEP09_PUBLIC']
            self.secret=os.environ['STEP09_SERVICE']
            key=base64.b64decode(os.environ['STEP09_DATA_KEY'],validate=True)
            if len(key)!=32: raise ValueError('AES-256')
        else:
            path=os.getenv('STEP09_LOCAL_DB')
            if path:
                key=base64.b64decode(os.environ['STEP09_LOCAL_KEY'],validate=True)
                if len(key)!=32: raise ValueError('AES-256')
            else: key=os.urandom(32)
            self.db=sqlite3.connect(path or ':memory:',check_same_thread=False)
            self.db.execute('create table if not exists records(owner text primary key, payload text)')
            self.db.execute('create table if not exists profiles(owner text primary key, child text unique, grade integer, email_key text unique)')
            self.db.commit()
        self.cipher=AESGCM(key)
        self.local_lookup_key=key

    def local_email_key(self,email):
        import hashlib,hmac
        return hmac.new(self.local_lookup_key,email.encode(),hashlib.sha256).hexdigest()

    def close(self):
        if not self.remote:
            self.db.close()
        self.sessions.clear()

    def call(self,method,path,token=None,service=False,**kwargs):
        key=self.secret if service else self.anon
        headers={'apikey':key}
        if service: headers['Prefer']='return=representation'
        if service or token: headers['Authorization']='Bearer '+(key if service else token)
        try:
            r=httpx.request(method,self.url+path,headers=headers,timeout=8,**kwargs)
        except httpx.RequestError: fail(503)
        if r.status_code in (401,403) or (path.startswith('/auth') and r.status_code==400): fail(401)
        if r.status_code==409: fail(409)
        if not r.is_success: fail(503)
        return r.json() if r.content else None

    def login(self,body):
        if self.remote:
            creds={k:body.get(k) for k in ('email','password')}
            if not all(isinstance(v,str) and v for v in creds.values()): fail(401)
            auth=self.call('POST','/auth/v1/token?grant_type=password',json=creds)
            token=auth['access_token']
            owner=self.call('GET','/auth/v1/user',token)['id']
            ttl=min(1800,int(auth['expires_in']))
        else:
            owner=body.get('account')
            if owner not in ('A','B'): fail(401)
            token=None
            ttl=1800
        ident=(owner,token)
        self.read(ident)
        sid=secrets.token_urlsafe(32)
        self.sessions[sid]=(ident,time.time()+ttl)
        return sid

    def verify(self,sid):
        ident,exp=self.sessions.get(sid,(None,0))
        if not ident or time.time()>=exp:
            self.sessions.pop(sid,None)
            fail(401)
        if self.remote and ident[1] is not None and self.call('GET','/auth/v1/user',ident[1])['id']!=ident[0]: fail(401)
        return ident

    def read(self,ident):
        owner,token=ident
        if self.remote:
            rows=self.call('GET','/rest/v1/bridge09',token,service=token is None,params={'owner':'eq.'+owner,'select':'owner,child,grade,payload,revision'})
            if len(rows)!=1 or rows[0]['owner']!=owner: fail()
            row=rows[0]
            payload=row['payload']
            child,grade,rev=row['child'],row['grade'],row['revision']
        else:
            row=self.db.execute('select payload from records where owner=?',(owner,)).fetchone()
            payload=row[0] if row else None
            profile=self.db.execute('select child,grade from profiles where owner=?',(owner,)).fetchone()
            child,grade=profile or self.local_profiles.get(owner,('local09-'+owner,3))
            rev=0
        state=dict(child=child,grade=grade,revision=rev,consent=False,opt=False,score=None,
                   history=[],plays=[],saved=[],queue=secrets.token_hex(16))
        if payload:
            raw=base64.b64decode(payload,validate=True)
            state.update(json.loads(self.cipher.decrypt(raw[:12],raw[12:],json.dumps([owner,child,grade]).encode())))
            if state['child']!=child or state['grade']!=grade: fail()
            state['revision']=rev
        else:
            self.save(ident,state)
        return state

    def save(self,ident,state):
        owner=ident[0]
        nonce=os.urandom(12)
        aad=json.dumps([owner,state['child'],state['grade']]).encode()
        enc=self.cipher.encrypt(nonce,json.dumps(state,allow_nan=False).encode(),aad)
        payload=base64.b64encode(nonce+enc).decode()
        if self.remote:
            rev=state['revision']
            rows=self.call('PATCH','/rest/v1/bridge09',service=True,
                params={'owner':'eq.'+owner,'child':'eq.'+state['child'],'grade':'eq.'+str(state['grade']),'revision':'eq.'+str(rev),'select':'revision'},
                json={'payload':payload,'revision':rev+1})
            if not rows: fail(409)
            state['revision']=rev+1
        else:
            self.db.execute('insert or replace into records values (?,?)',(owner,payload))
            self.db.commit()
