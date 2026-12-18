import os, unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.v09.server import create
from app.v09.storage import Store
class V11(unittest.TestCase):
 def test_map_configuration(self):
  with patch.dict(os.environ, {'KAKAO_JS_KEY':'public-test-key'}), TestClient(create(final=True)) as c:
   r=c.get('/parent/map/kakao-config.js'); self.assertEqual(r.status_code,200); self.assertIn('public-test-key',r.text); self.assertIn('javascript',r.headers['content-type'])
 def test_signup_rollback(self):
  b=dict(nickname='Test',region='서울',childId='rollback-kid',childName='Kid',childGrade=3,supportTags=[],consentSigned=True,email='rollback@example.invalid',password='test-password-123',childPin='123456')
  with TestClient(create(final=True),headers={'X-Bridge':'09'}) as c:
   with patch.object(Store,'save',side_effect=RuntimeError('test failure')):
    self.assertEqual(c.post('/api/v1/auth/parent-signup',json=b).status_code,503)
   self.assertEqual(c.post('/api/v1/auth/parent-signup',json=b).status_code,200)
