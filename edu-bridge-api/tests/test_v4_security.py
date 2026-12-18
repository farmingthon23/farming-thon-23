import unittest
from fastapi.testclient import TestClient
from app.v09.server import create
class Security(unittest.TestCase):
 def test_roles_and_origin(self):
  with TestClient(create(final=True),headers={'X-Bridge':'09'}) as c:
   b=dict(nickname='Test',region='서울',childId='security-kid',childName='Kid',childGrade=3,supportTags=[],consentSigned=True,email='security@example.invalid',password='test-password-123',childPin='123456')
   self.assertEqual(c.post('/api/v1/auth/parent-signup',json=b).status_code,200)
   self.assertEqual(c.post('/api/v1/sessions',json={}).status_code,403)
   self.assertEqual(c.post('/api/v1/preference',json={'enabled':True},headers={'Origin':'https://evil.invalid'}).status_code,403)
   self.assertIsNone(c.get('/api/v1/auth/session').json()['queue'])
   c.post('/api/v1/auth/saved',json={'id':'sup:test'})
   c.post('/api/v1/withdraw',json={})
   self.assertEqual(c.get('/api/v1/auth/saved').json()['ids'],[])
   self.assertEqual(c.get('/shared/%2e%2e/parent/feed/index.html').status_code,404)
