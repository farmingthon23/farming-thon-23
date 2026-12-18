import unittest,json
from fastapi.testclient import TestClient
from app.v09.server import create,ROOT
class Final(unittest.TestCase):
 def test_flow(self):
  with TestClient(create(final=True),headers={'X-Bridge':'09'}) as c:
   def post(p,b,status=200):
    r=c.post('/api/v1/'+p,json=b);self.assertEqual(r.status_code,status,(p,r.text));return r
   self.assertIn('auth/child-login.html',c.get('/').text)
   self.assertEqual(c.get('/parent/map/index.html').status_code,200)
   b=dict(nickname='Test',region='서울',childId='test-kid',childName='Kid',childGrade=3,supportTags=['care-gap','mentoring'],consentSigned=True,email='test@example.invalid',password='test-password-123',childPin='123456')
   post('auth/parent-signup',b); self.assertEqual(c.get('/api/v1/auth/session').json()['region'],'서울')
   for p in ['parent/feed/index.html','parent/map/index.html','parent/support/index.html','parent/care/index.html','data/supports.json','data/institutions.json']: self.assertEqual(c.get('/'+p).status_code,200,p)
   post('example',{});post('preference',{'enabled':True});self.assertEqual(len(c.get('/api/v1/feed/shortform').json()['cards']),10)
   post('auth/saved',{'id':'sup:test'});self.assertEqual(c.get('/api/v1/auth/saved').json()['ids'],['sup:test'])
   post('logout',{});post('auth/child-login',{'childId':'test-kid','pin':'000000'},401);post('auth/child-login',{'childId':'test-kid','pin':'123456'})
   self.assertEqual(c.get('/parent/map/index.html').status_code,200);self.assertEqual(c.get('/api/v1/report').status_code,403)
   self.assertEqual(c.get('/child/games/g01/index.html').status_code,200)
   p=next((ROOT.parent/'analysis_source/dev_records17').glob('*.session.json'));s=json.loads(p.read_text());s.update(child_id='test-kid',grade=3);post('sessions',s);post('sessions',s)
   post('logout',{});post('auth/parent-login',{'email':b['email'],'password':b['password']});self.assertEqual(c.get('/api/v1/report').json()['play']['received'],1)
   post('logout',{});post('auth/parent-signup',{**b,'email':'other@example.invalid','childId':'other-kid','supportTags':['edu-benefit']});post('example',{});post('preference',{'enabled':True});self.assertEqual(len(c.get('/api/v1/feed/shortform').json()['cards']),12);self.assertEqual(c.get('/api/v1/report').json()['play']['received'],0);post('logout',{});post('auth/parent-login',{'email':b['email'],'password':b['password']});
   post('withdraw',{});post('logout',{});post('auth/child-login',{'childId':'test-kid','pin':'123456'},401)
