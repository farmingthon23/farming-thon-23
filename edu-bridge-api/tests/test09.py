"""팀 개발 계정 없이 실행하는 접근 권한, 추천, 저장소 검사."""
import unittest,json,copy,time,os,base64
from unittest.mock import patch
from datetime import datetime
from fastapi.testclient import TestClient
from app.v09.server import create,ROOT
from app.v09.policy import rank,card,decide,catalog
from app.v09.storage import Store
from app.adapters.risk_model import predict
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

class Checks(unittest.TestCase):
    def setUp(self):
        self.app=create()
        self.store=self.app.state.store
        self.addCleanup(self.store.db.close)
        self.c=TestClient(self.app,base_url='http://testserver/api/v1/',headers={'X-Bridge':'09'})
        self.addCleanup(self.c.close)
        self.body=dict(childId='local09-A',childGrade=3,nickname='test',regionCode='demo',supportTags=['care_gap'],consentSigned=True)
        self.login('A')
        self.post('guardian/signup',self.body)
    def post(self,path,body=None,status=200):
        r=self.c.post(path,json=body or {})
        self.assertEqual(r.status_code,status,path)
    def login(self,a): self.post('login',dict(account=a))
    def cards(self):
        r=self.c.get('feed/shortform')
        self.assertIn('no-store',r.headers['cache-control'])
        data=r.json()
        self.assertEqual(set(data),{'cards'})
        for c in data['cards']:
            self.assertEqual(set(c),set('id type title summary regionCode tags targetUrl institutionName'.split()))
            self.assertNotRegex(json.dumps(c),'voucher|care_gap|Q[1-4]|score|child_id|mode')
        return data['cards']
    def test_ownership(self):
        for changes in [dict(childGrade=1),dict(childId='local09-B'),dict(childGrade=True),dict(extra=1)]:
            self.post('guardian/signup',{**self.body,**changes},422 if 'extra' not in changes and changes.get('childGrade') is True else 403)
        self.post('questionnaire',{'answer':True},403)
        self.assertEqual(self.c.get('report?childId=other').status_code,403)
    def test_expiration(self):
        sid=self.c.cookies['bridge09']
        self.store.sessions[sid]=(self.store.sessions[sid][0],0)
        for path in ['me','care','report','feed/shortform','analysis']:
            self.assertEqual(self.c.get(path).status_code,401)
        self.post('sessions',{},401)
    def test_switch(self):
        self.post('save',{'id':'card-01'})
        self.post('logout')
        self.assertEqual(self.c.get('care').status_code,401)
        self.login('B')
        self.post('guardian/signup',{**self.body,'childId':'local09-B'})
        self.assertEqual(self.c.get('care').json(),{'cards':[]})
        self.login('A')
        self.assertEqual(len(self.c.get('care').json()['cards']),1)
    def test_prefs(self):
        self.post('example')
        self.assertEqual(len(self.cards()),12)
        self.post('preference',{'enabled':True})
        c=self.cards()
        self.assertEqual(len(c),10)
        self.assertEqual(sum(x['type']=='learning-guide' for x in c),3)
        self.assertEqual(c[0]['tags'],['basics'])
        self.post('guardian/signup',{**self.body,'supportTags':['voucher','voucher']})
        self.post('preference',{'enabled':True})
        self.assertEqual(len(self.cards()),12)
        self.assertEqual(sum(x['type']=='learning-guide' for x in self.cards()),3)
        self.post('withdraw')
        self.assertEqual(len(self.cards()),12)
        self.assertEqual(self.c.get('report').status_code,403)
        self.post('preference',{'enabled':True},403)
    def test_q(self):
        pool=[card(str(i),kind,'예시','reading') for i,kind in enumerate(['free']*8+['education']*15+['learning-guide']*8)]
        for q,n in [('Q1',6),('Q2',5)]:
            cards=rank(pool,q)
            self.assertEqual(len(set(x['id'] for x in cards)),20)
            self.assertEqual(sum(x['type']=='learning-guide' for x in cards),n)
        self.assertEqual(rank(pool,'Q3')[0]['type'],'free')
        self.assertEqual(rank(pool,'Q4')[0]['type'],'education')
        self.assertEqual(rank([],None),[])
        with self.assertRaises(ValueError): rank(pool,'Q5')
    def test_crypto(self):
        payload=self.store.db.execute('select payload from records').fetchone()[0]
        self.assertNotIn('score',payload)
        self.store.cipher=AESGCM(os.urandom(32))
        self.assertEqual(self.c.get('report').status_code,503)
    def test_history(self):
        h=json.loads((ROOT/'tests/history09.json').read_text(encoding='utf-8'))
        now=datetime.fromisoformat(h[-1]['started_at'])
        self.assertEqual(decide(h,2,now),'Q1')
        self.assertIsNone(decide(h[:1],2,now))
        self.assertIsNone(decide(h,None,now))
        self.assertEqual(len(set(json.dumps(s['trials']) for s in h)),4)
        h[0]['child_id']='other'
        self.assertIsNone(decide(h,1,now))
    def test_games(self):
        paths=list((ROOT.parent/'analysis_source/dev_records17').glob('*.session.json'))
        self.assertEqual(len(paths),12)
        for p in paths:
            s=json.loads(p.read_text(encoding='utf8'))
            s.update(grade=3,child_id='local09-A')
            self.assertFalse(predict(s)['valid'])
            self.post('sessions',{**s,'grade':1},403)
            self.post('sessions',{**s,'child_id':'local09-B'},403)
            self.post('sessions',{**s,'synthetic':True},422)
            self.post('sessions',s)
            self.post('sessions',s)
            self.post('sessions',{**s,'duration_ms':s['duration_ms']+1},409)
        self.assertEqual(self.c.get('report').json()['play']['received'],12)
    def test_remote_contract(self):
        # 원격 요청 형식만 검산한다. 실제 Supabase 호출 없음.
        with patch.dict(os.environ,STEP09_URL='https://sandbox.supabase.co',STEP09_PUBLIC='dummy',STEP09_SERVICE='dummy',STEP09_DATA_KEY=base64.b64encode(os.urandom(32)).decode()):
            repo=Store(True)
        row=dict(owner='abc',child='linked',grade=2,revision=0,payload=None)
        def mock(method,path,*args,**kw):
            if path.startswith('/auth/v1/token'):return dict(access_token='dummy',expires_in=200)
            if path.startswith('/auth/v1/user'):return dict(id='abc')
            if method=='PATCH':
                self.assertTrue(kw['service'])
                row.update(kw['json'])
            else:self.assertFalse(kw.get('service',False))
            return [row.copy()]
        repo.call=mock
        sid=repo.login(dict(email='demo',password='test'))
        self.assertEqual(repo.read(repo.verify(sid))['child'],'linked')
        row['owner']='other'
        with self.assertRaises(Exception):repo.read(repo.verify(sid))

class Additional(unittest.TestCase):
    def test_fast_correct_no_extra_guides(self):
        # 분석기 입력의 반응시간과 정오답을 바꿔 추천 경계만 검사한다.
        h=json.loads((ROOT/'tests/history09.json').read_text(encoding='utf-8'))
        for s in h:
            for t in s['trials']:
                t.update(rt_ms=400,is_correct_first=True,result='correct_first',wrong_count=0,
                         retry_count=0,hint_count=0,hint_level_max=0,error_type=[],rt_after_help_ms=None)
                e=t['extra']
                e.update(input_seq=e['synthetic_target'],synthetic_submission=e['synthetic_target'],
                         synthetic_retry_submission=None,synthetic_hint_ms=None)
        self.assertIn(decide(h,2,datetime.fromisoformat(h[-1]['started_at'])),(None,'Q3'))
