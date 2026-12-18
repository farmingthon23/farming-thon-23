import unittest
from fastapi.testclient import TestClient
from app.v09.server import create
class PublicNavigation(unittest.TestCase):
 def test_guest_public_private(self):
  with TestClient(create(final=True),headers={'X-Bridge':'09'}) as c:
   for p in ('about.html','parent/map/index.html','parent/support/index.html','parent/support/detail.html','parent/faq/index.html','data/institutions.json','data/supports.json'):
    self.assertEqual(c.get('/'+p).status_code,200,p)
   for p in ('parent/feed/index.html','parent/care/index.html','child/games/g01/index.html','api/v1/report','api/v1/auth/session','api/v1/auth/saved'):
    self.assertIn(c.get('/'+p).status_code,(401,403),p)
   self.assertIn(c.post('/api/v1/auth/saved',json={'id':'sup:test'}).status_code,(401,403))
