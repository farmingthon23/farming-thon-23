import unittest
from step05.audit11 import audit,inspect,ROOT
from step05.session_reader import normalize
from test_quality07 import make
class AuditTests(unittest.TestCase):
 def test_retry(self):
  s=make(); t=s['trials'][0];t.update(is_correct_first=False,hint_count=1,hint_level_max=1,retry_count=1,result='correct_after_hint',wrong_count=1);r=audit(normalize(s));self.assertEqual([r['counts'][k] for k in ('first_wrong','hint_trials','retry_trials','final_success')],[1,1,1,10])
 def test_hint3(self):
  s=make();s['trials'][0].update(hint_count=1,hint_level_max=3);self.assertEqual(audit(normalize(s))['eligible_metrics']['acc_first']['denominator'],9)
 def test_red(self):
  s=make(15,15,'go_nogo');s['trials'][0].update(rt_ms=None,extra={'signal':'nogo'},result='correct_first');r=audit(normalize(s));self.assertEqual(r['eligible_metrics']['commission_rate']['fraction'],0)
 def test_boundary(self):
  s=make(2);s['stopped_early']=True;self.assertEqual(audit(normalize(s))['quality'],'eligible');s['status']='abandoned';self.assertEqual(audit(normalize(s))['quality'],'excluded')
 def test_switch(self):
  s=make(12,12,'rule_shift',4)
  for i,t in enumerate(s['trials']):t.update(rt_ms=1700 if i==1 else 1200,extra={'prev_rule':None if i==0 else 'a','is_switch':i==1})
  self.assertEqual(audit(normalize(s))['eligible_metrics']['switch_cost_ms'],500)
 def test_robot(self):
  r=inspect(ROOT/'analyzer_samples/seq_tap_completed.session.json')['sessions'][0];self.assertEqual(r['counts']['played'],10);self.assertEqual(r['quality'],'excluded');self.assertIsNone(r['eligible_metrics'])
 def test_legacy(self):self.assertEqual(inspect(ROOT/'sample.json')['format'],'legacy_events')
