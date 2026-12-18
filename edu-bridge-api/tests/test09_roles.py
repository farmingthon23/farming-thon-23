import unittest
from fastapi.testclient import TestClient
from app.v09.server import create
class Roles(unittest.TestCase):
    def test_split(self):
        with TestClient(create(),headers={'X-Bridge':'09'}) as c:
            self.assertIn('/child-entry',c.get('/').text)
            self.assertNotIn('id="games"',c.get('/parent-entry').text)
            self.assertEqual(c.get('/child/play/index.html').status_code,401)
            self.assertEqual(c.post('/api/v1/child-login',json={'account':'A'}).status_code,403)
            self.assertEqual(c.post('/api/v1/login',json={'account':'A'}).status_code,200)
            self.assertEqual(c.post('/api/v1/guardian/signup',json=dict(nickname='test',regionCode='demo',childId='local09-A',childGrade=3,supportTags=['care_gap'],consentSigned=True)).status_code,200)
            self.assertEqual(c.get('/games09/1').status_code,403)
            self.assertEqual(c.get('/parent/feed/index.html').status_code,200)
            self.assertEqual(c.post('/api/v1/child-login',json={'account':'A'}).status_code,200)
            self.assertEqual(c.get('/child/play/index.html').status_code,200)
            self.assertEqual(c.get('/games09/1').status_code,200)
            self.assertNotIn('opt',c.get('/api/v1/me').json())
            for path in ['report','feed/shortform','care']:
                self.assertEqual(c.get('/api/v1/'+path).status_code,403)
            for path in ['example','preference','guardian/signup','withdraw','save']:
                self.assertEqual(c.post('/api/v1/'+path,json={}).status_code,403)
            self.assertEqual(c.get('/parent/feed/index.html').status_code,403)
