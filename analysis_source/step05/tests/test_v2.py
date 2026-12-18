import unittest
from step05.distribution_check import grade_control,repeat_control,plan600
class V2Tests(unittest.TestCase):
    def test_grade(self):
        r=grade_control(); self.assertTrue(r['passed']); self.assertEqual([min(x['lengths']) for x in r['runs']],[3,4,5])
    def test_repeat(self):
        a,b=repeat_control(); self.assertEqual(a['observed_wrong']['fraction'],.4); self.assertEqual(b['observed_wrong']['fraction'],.4); self.assertEqual([a['repeated_error_types'],b['repeated_error_types']],[0,1]); self.assertEqual([a['error_sessions']['sequence_confusion'],b['error_sessions']['sequence_confusion']],[1,2])
    def test_plan(self):
        p=plan600(); self.assertEqual(p['children'],600); self.assertEqual(p['questions'],12000); self.assertEqual([sum(v for k,v in p['types'].items() if k.startswith(str(g))) for g in (1,2,3)],[200]*3)
