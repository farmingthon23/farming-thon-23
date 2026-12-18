import json, unittest
from fastapi.testclient import TestClient
from app.v09.server import create, ROOT
from app.v09.model_input import prepare
from app.adapters.support import support_adapter

class V6(unittest.TestCase):
 def test_adapter(self):
  self.assertEqual(support_adapter(False).score(['care-gap','care-gap']),2)
  self.assertIsNone(support_adapter(True).score(['care-gap']))
  self.assertIsNone(support_adapter(False).score(['unknown']))
 def test_model_input(self):
  records=list((ROOT.parent/'analysis_source/dev_records17').glob('*.session.json'))
  self.assertTrue(records)
  results=[prepare(json.loads(p.read_text())) for p in records+[ROOT/'tests/sample.json']]
  self.assertTrue(any(r['status']=='model_unapproved' for r in results))
  self.assertTrue(all(r['status'] in ('model_unapproved','quality_hold','feature_hold') for r in results))
 def test_withdraw(self):
  app=create(final=True)
  with TestClient(app,headers={'X-Bridge':'09'}) as parent, TestClient(app,headers={'X-Bridge':'09'}) as child:
   b=dict(nickname='Test',region='서울',childId='v6-kid',childName='Kid',childGrade=3,supportTags=[],consentSigned=True,email='v6@example.invalid',password='test-password-123',childPin='123456')
   self.assertEqual(parent.post('/api/v1/auth/parent-signup',json=b).status_code,200)
   self.assertEqual(child.post('/api/v1/auth/child-login',json={'childId':'v6-kid','pin':'123456'}).status_code,200)
   self.assertEqual(parent.post('/api/v1/withdraw',json={}).status_code,200)
   self.assertEqual(child.get('/api/v1/me').status_code,403)
   self.assertEqual(parent.post('/api/v1/auth/saved',json={'id':'sup:test'}).status_code,403)
