import unittest,json
from fastapi.testclient import TestClient
from app.v09.server import create,ROOT
class V7(unittest.TestCase):
 def test_withdraw_erases_plays(self):
  app=create(final=True)
  with TestClient(app,headers={'X-Bridge':'09'}) as p, TestClient(app,headers={'X-Bridge':'09'}) as c:
   b=dict(nickname='Test',region='서울',childId='v7-kid',childName='Kid',childGrade=3,supportTags=[],consentSigned=True,email='v7@example.invalid',password='test-password-123',childPin='123456')
   self.assertEqual(p.post('/api/v1/auth/parent-signup',json=b).status_code,200)
   self.assertEqual(c.post('/api/v1/auth/child-login',json={'childId':'v7-kid','pin':'123456'}).status_code,200)
   s=json.loads(next((ROOT.parent/'analysis_source/dev_records17').glob('*.session.json')).read_text());s.update(child_id='v7-kid',grade=3)
   self.assertEqual(c.post('/api/v1/sessions',json=s).status_code,200)
   ident=app.state.store.verify(p.cookies['bridge09']);old=app.state.store.read(ident)['queue']
   self.assertEqual(p.post('/api/v1/withdraw',json={}).status_code,200)
   state=app.state.store.read(ident);self.assertEqual(state['plays'],[]);self.assertNotEqual(old,state['queue'])
   self.assertEqual(c.post('/api/v1/sessions',json=s).status_code,403)
