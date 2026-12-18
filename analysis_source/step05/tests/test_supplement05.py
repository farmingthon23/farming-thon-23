import unittest
from step05.supplement05 import *
class TestSupplement(unittest.TestCase):
 def test_motor(self):
  n=dict(status='provisional',median=100,mad=10)
  self.assertTrue(motor_flag(131,n)); self.assertFalse(motor_flag(120,n)); self.assertIsNone(motor_flag(None,n))
 def test_forms(self):
  r=form_stats([('a','A',1),('a','A',0),('b','B',0)])
  self.assertEqual(r['A']['children'],1); self.assertEqual(r['A']['median'],.5); self.assertIsNone(r['C']['median'])
 def test_parent(self):
  self.assertEqual(parent_score([True,False,True,False]),(.5,True)); self.assertEqual(parent_score([True,None,False]),(None,None))
 def test_repeat(self):
  m={'error_session_counts':{'swap':1}}; self.assertIsNone(repeated_errors([m])); self.assertEqual(repeated_errors([m,m]),1)
 def test_schema(self):
  r=schema20([{'a':i,'b':1-i,'c':2,'d':None} for i in range(4)])
  self.assertEqual(r['columns'],['a']); self.assertEqual(r['excluded']['b'],'linear_dependency')
 def test_domain(self):
  r=[dict(game_id=g,date=d,z=z,session_no_game=i,status='completed') for i,(g,d,z) in enumerate([('a','1',-1.6),('b','1',-.8),('a','2',-1.2),('b','2',-1.1)],1)]
  self.assertTrue(domain19(r,['a','b'])['domain_signal']); r[-1]['status']='abandoned'; self.assertFalse(domain19(r,['a','b'])['domain_signal'])
