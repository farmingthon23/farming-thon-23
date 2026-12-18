import unittest,json
from fastapi.testclient import TestClient
from app.v09.server import create,WEB
class LatestTeam(unittest.TestCase):
 def test_detail_protected(self):
  with TestClient(create(final=True)) as c:
   self.assertIn(c.get('/parent/support/detail.html').status_code,(401,403))
   self.assertEqual(c.get('/parent/support/support-data.js').status_code,200)
 def test_catalog_unique(self):
  rows=json.loads((WEB/'data/supports.json').read_text(encoding='utf-8'))
  self.assertEqual(len(rows),len({r['id'] for r in rows}))
  self.assertTrue(rows)
