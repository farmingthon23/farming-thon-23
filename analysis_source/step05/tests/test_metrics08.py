import unittest
from step05.metrics08 import metrics

def t(ok=True,rt=1200,extra=None,tags=(),hint=0):
    return dict(is_correct_first=ok,rt_ms=rt,extra=extra or {},error_tags_unique=list(tags),hint_count=hint,hint_level_max=hint,retry_count=0,result='correct_first' if ok else 'wrong',load=3)
class TestMetrics(unittest.TestCase):
    def test_01_memory(self):
        for g in ('seq_tap','digit_back'): self.assertEqual(metrics(g,[t(),t(False)],3)['primary_value'],.5)
    def test_02_attention(self):
        self.assertEqual(metrics('sign_search',[t(extra={'hits':2,'targets':2}),t(extra={'hits':1,'targets':4})],3)['primary_value'],.5)
        self.assertEqual(metrics('go_nogo',[t(False,extra={'signal':'nogo'},tags=['commission'])]+[t(rt=None,extra={'signal':'nogo'})]*3,3)['primary_value'],.25)
    def test_03_reasoning(self):
        self.assertEqual(metrics('pattern_pick',[t()],3)['primary_value'],1)
        rows=[t(rt=1700,extra={'prev_rule':'a','is_switch':True}),t(rt=1200,extra={'prev_rule':'b','is_switch':False}),t(rt=9000,extra={'prev_rule':None,'is_switch':False})]
        self.assertEqual(metrics('rule_shift',rows,4)['primary_value'],500); self.assertIsNone(metrics('rule_shift',rows,3)['primary_value'])
    def test_04_learning(self):
        for g in ('word_pic','num_sense'): self.assertEqual(metrics(g,[t(),t(False)],3)['primary_value'],.5)
    def test_05_perception(self):
        rows=[t(i<4,extra={'is_same':True}) for i in range(5)]+[t(i<3,extra={'is_same':False}) for i in range(5)]
        self.assertAlmostEqual(metrics('sound_same',rows,3)['primary_value'],.7); self.assertIsNone(metrics('sound_same',rows[:5],3)['primary_value']); self.assertEqual(metrics('pic_match',[t()],3)['primary_value'],1)
    def test_06_common(self):
        v=metrics('seq_tap',[t(),t(False,hint=3),t(rt=100)],3,600); self.assertEqual(v['primary_value'],1); self.assertEqual(v['rt_rel'],2); self.assertEqual(v['hint_rate']['denominator'],3)
