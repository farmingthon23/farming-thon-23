import unittest
from step05.generator09 import generate,verify,G
from step05.session_reader import normalize
from step05.quality07 import assess
class Test09(unittest.TestCase):
 def test_single(self):
  r,_=generate(1,schedule=[[G[0]]],single=True); self.assertEqual(verify(r)['trials'],10); self.assertTrue(normalize(r[0])['valid'])
 def test_nine(self):
  r,_=generate(2,schedule=[G[:2]]*2); self.assertEqual(verify(r)['trials'],360); self.assertTrue(verify(r)['daily_pairing'])
 def test_progress(self):
  r,_=generate(3,schedule=[G[:2]]*11,single=True,force=lambda *a:True); verify(r); self.assertEqual(r[-1]['level'],10)
 def test_switch(self):
  r,_=generate(4,schedule=[['rule_shift']],single=True,start_level=10); self.assertEqual(sum(t['extra']['is_switch'] for t in r[0]['trials']),8)
 def test_red(self):
  r,_=generate(5,schedule=[['go_nogo']],single=True,force=lambda *a:True); red=[t for t in r[0]['trials'] if t['extra']['signal']=='nogo']; self.assertEqual(len(red),3); self.assertTrue(all(t['rt_ms'] is None and t['is_correct_first'] for t in red))
 def test_boundaries(self):
  for b,expected in [('early','eligible'),('abandoned','excluded'),('partial','excluded')]:
   r,_=generate(6,schedule=[G[:1]],single=True,boundary=b); self.assertEqual(assess(normalize(r[0]))['quality'],expected) if b!='partial' else self.assertFalse(normalize(r[0])['valid'])
