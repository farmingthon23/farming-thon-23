import unittest
from step05.analysis05 import norm,zscore,label,domain_result,overall,progress
class Test05(unittest.TestCase):
 def test_norm(self):
  self.assertEqual(norm({'a':[.5]*30})['status'],'insufficient')
  self.assertEqual(norm({str(i):[.5] for i in range(29)})['status'],'insufficient')
  self.assertEqual(norm({str(i):[.5] for i in range(30)})['status'],'zero_mad')
  n=norm({str(i):[i] for i in range(30)}); self.assertEqual(n['status'],'provisional')
  n=dict(status='provisional',median=.8,mad=.1); self.assertAlmostEqual(zscore(.6,n,'acc_first'),-1.349,places=3); self.assertGreater(zscore(.6,n,'commission_rate'),0)
 def test_boundaries(self):
  for z,expected in [(-.7,'borderline'),(-1,'signal'),(-1.5,'strong_signal')]:
   self.assertEqual(label(z),expected); self.assertEqual(label(z-1e-8),expected); self.assertNotEqual(label(z+1e-8),expected)
 def test_days(self):
  rows=[dict(game_id=g,date=d,z=z,session_no_game=i) for i,(g,d,z) in enumerate([('a','1',-1.6),('b','1',-.8),('a','2',-1.2),('b','2',-1.1)],1)]
  self.assertTrue(domain_result(rows,['a','b'])['domain_signal']); self.assertFalse(domain_result(rows[:3],['a','b'])['domain_signal']); self.assertTrue(domain_result(rows[:3],['a','b'])['insufficient_data'])
  for r in rows:r['date']='1'
  self.assertEqual(domain_result(rows,['a','b'])['signal_days'],1)
 def test_overall(self):
  def d(s,p=None,i=False):return dict(domain_signal=s,parent_match=p,insufficient_data=i)
  for rows,want in [([d(False)],'keep_observing'),([d(True)],'watch_closely'),([d(True,True)]*2,'refer_assessment'),([d(True,False)]*2,'watch_closely'),([d(True)]*2,'hold'),([d(True)]*3,'refer_assessment'),([d(False,i=True)],'hold')]:self.assertEqual(overall(rows),want)
 def test_progress(self):
  def r(i,l,p):return dict(session_no_game=i,level=l,recorded_passed=p,recomputed_passed=p,status='completed',input_errors=[],pass_mismatch=False)
  rows=[r(1,1,False),r(2,1,True),r(3,2,True)]; self.assertEqual(progress(rows)[1]['level_reached'],0); self.assertEqual(progress(rows)[3]['level_reached'],2); self.assertIsNone(progress(rows[1:])[2]['level_reached'])
