import unittest, tempfile, os, base64
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.v09.server import create

class Persistence(unittest.TestCase):
 def test_restart(self):
  with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {'STEP09_LOCAL_DB':str(Path(d)/'dev.sqlite'),'STEP09_LOCAL_KEY':base64.b64encode(os.urandom(32)).decode()}):
   b=dict(nickname='Test',region='서울',childId='v10-kid',childName='Kid',childGrade=3,supportTags=[],consentSigned=True,email='v10@example.invalid',password='test-password-123',childPin='123456')
   with TestClient(create(final=True),headers={'X-Bridge':'09'}) as c:
    self.assertEqual(c.post('/api/v1/auth/parent-signup',json=b).status_code,200)
   with TestClient(create(final=True),headers={'X-Bridge':'09'}) as c:
    self.assertEqual(c.post('/api/v1/auth/parent-login',json={k:b[k] for k in ('email','password')}).status_code,200)
    self.assertEqual(c.get('/api/v1/auth/session').json()['child'],'v10-kid')
    self.assertEqual(c.post('/api/v1/auth/child-login',json={'childId':'v10-kid','pin':'123456'}).status_code,200)
    self.assertEqual(c.post('/api/v1/auth/child-login',json={'childId':'v10-kid','pin':'123457'}).status_code,401)
   self.assertNotIn(b'test-password-123',Path(d,'dev.sqlite').read_bytes())
