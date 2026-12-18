import unittest,json,copy
from pathlib import Path
from analysis03.session_reader import normalize
from analysis03.quality07 import assess,history,C
BASE=json.loads((Path(__file__).parents[2]/'analyzer_samples/seq_tap_completed.session.json').read_text(encoding="utf-8"))
def make(n=10,exp=10,g='seq_tap',level=3):
 s=copy.deepcopy(BASE); s.update(game_id=g,level=level,status='completed',form_id='A'); s['domain']={'seq_tap':'working_memory','sign_search':'attention','rule_shift':'reasoning','go_nogo':'attention','sound_same':'perception'}[g]; t=copy.deepcopy(BASE['trials'][-1]); s['trials']=[dict(t,trial_no=i+1,level=level,rt_ms=500,is_correct_first=True,hint_count=0,hint_level_max=0,extra={}) for i in range(n)]; s['level_result'].update(expected_trials=exp,played_trials=n,passed=n==exp); return s
def a(s): return assess(normalize(s))
class Quality(unittest.TestCase):
 def test_boundaries(self):
  for n,e,g,l in [(6,8,'sign_search',3),(7,8,'sign_search',3),(8,10,'seq_tap',3),(9,12,'rule_shift',6),(10,12,'rule_shift',6),(9,11,'rule_shift',4),(12,15,'go_nogo',3)]:
   with self.subTest(n=n,e=e): self.assertEqual('low_played' in a(make(n,e,g,l))['reasons'],n/e<.8)
 def test_fast(self):
  s=make(); s['trials'][0]['rt_ms']=149;s['trials'][1]['rt_ms']=149;self.assertNotIn('fast',a(s)['reasons']);s['trials'][2]['rt_ms']=149;self.assertIn('fast',a(s)['reasons'])
 def test_timeout(self):
  s=make();
  for t in s['trials'][:3]:t['result']='timeout'
  self.assertNotIn('timeout',a(s)['reasons']);s['trials'][3]['result']='skipped';self.assertIn('timeout',a(s)['reasons'])
 def test_hint(self):
  s=make();s['trials'][0]['hint_count']=1;s['trials'][0]['hint_level_max']=3; r=a(s);self.assertEqual(r['analysis_accuracy']['denominator'],9);self.assertFalse(r['recomputed_passed']);self.assertEqual(r['played']['numerator'],10)
 def test_pass(self):
  s=make();s['trials'][0]['is_correct_first']=False;s['trials'][1]['is_correct_first']=False;self.assertTrue(a(s)['recomputed_passed']);s['trials'][0]['hint_count']=1;self.assertFalse(a(s)['recomputed_passed'])
 def test_max(self): self.assertEqual(a(make(level=10))['next_level_draft'],10)
 def test_early(self):
  s=make(2);s['stopped_early']=True;r=a(s);self.assertNotIn('low_played',r['reasons']);self.assertFalse(r['recomputed_passed']);self.assertFalse(r['input_errors'])
 def test_abandoned(self):
  s=make(2);s['status']='abandoned';self.assertIn('abandoned',a(s)['reasons'])
 def test_nogo(self):
  s=make(15,15,'go_nogo');s['trials'][0].update(rt_ms=None,extra={'signal':'nogo'});self.assertEqual(a(s)['fast']['denominator'],14)
 def test_bias(self):
  s=make(g='sound_same');
  for t in s['trials']:t['extra']['first_choice_idx']=1
  self.assertIn('choice_bias',a(s)['reasons']);s['trials'][0]['extra']['first_choice_idx']=0;self.assertNotIn('choice_bias',a(s)['reasons'])
 def test_history(self):
  s=make();s['session_no_game']=1;r=a(s);self.assertEqual(history([r],True)[0]['runs_to_clear'],{3:1});self.assertIsNone(history([r])[0]['runs_to_clear']);r['session_no_game']=2;self.assertIsNone(history([r],True)[0]['runs_to_clear'])
 def test_dates(self):
  s=make();s['session_no_game']=1;s['level_result']['passed']=False;s['trials'][0]['hint_count']=1;r=a(s);s['session_no_game']=2;s['trials'][0]['hint_count']=0;s['level_result']['passed']=True;q=a(s);q['date']='2026-12-20';self.assertEqual(history([q,r],True)[0]['runs_to_clear'],{3:2})
 def test_bank(self): self.assertEqual(sum(len(l) for g in C['expected'].values() for l in g.values()),300)
