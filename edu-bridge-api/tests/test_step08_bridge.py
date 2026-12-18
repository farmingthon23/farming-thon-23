import unittest
from fastapi.testclient import TestClient
from demo import create_demo
from app.strategies.step08_policy import classify,safe_report
class Auto(unittest.TestCase):
 def setUp(self):
  self.app=create_demo(automatic=True); self.client=TestClient(self.app); self.repo=self.app.state.demo_repo
 def test_auto(self):
  self.assertEqual(self.client.get('/api/v1/feed/shortform?ratio=0.9').json(),dict(guideRatio=.3,weights={},minGuideGap=2))
 def test_revoke(self):
  self.repo.revoke('demo-parent','demo-child'); self.assertIsNone(self.client.get('/api/v1/feed/shortform').json()['guideRatio'])
 def test_owner(self): self.assertIsNone(self.repo.get('other','demo-child'))
 def test_insufficient(self):
  score,sessions=self.repo.get('demo-parent','demo-child'); self.repo.put('demo-parent','demo-child',True,True,score,sessions[:1]); self.assertIsNone(self.client.get('/api/v1/feed/shortform').json()['guideRatio'])
 def test_report(self): self.assertEqual(safe_report({'level':{'secret':1},'session_count':True,'hint_resolved_count':2,'child_id':'secret'}),dict(level=None,session_count=None,hint_resolved_count=2))
 def test_q2(self):
  _,sessions=self.repo.get('demo-parent','demo-child'); self.repo.put('demo-parent','demo-child',True,True,1,sessions); self.assertEqual(self.client.get('/api/v1/feed/shortform').json()['guideRatio'],.25)
