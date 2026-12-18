import unittest
from fastapi.testclient import TestClient
from app.v09.server import create
class Demo(unittest.TestCase):
 def test_demo_public_only(self):
  with TestClient(create(final=True),headers={'X-Bridge':'09'}) as c:
   for p in ['child/play/index.html']+[f'child/games/g{i:02}/index.html' for i in range(1,11)]:
    self.assertIn(c.get('/'+p).status_code,(401,403))
    self.assertEqual(c.get('/'+p+'?demo=1').status_code,200)
   for p in ['parent/feed/index.html','api/v1/auth/session','api/v1/report']:
    self.assertIn(c.get('/'+p+'?demo=1').status_code,(401,403))
   self.assertIn(c.post('/api/v1/sessions?demo=1',json={}).status_code,(401,403))
