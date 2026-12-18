import unittest, tempfile, json, hashlib
from pathlib import Path
from step05.distribution_check import cohort, split, run
class DistributionTests(unittest.TestCase):
    def test_counts(self):
        r,p,k=cohort(10,2026); self.assertEqual(len(p),90); self.assertEqual(len(k),1800); self.assertEqual(len({x['child_id'] for x in p}),90)
    def test_split(self):
        _,p,_=cohort(10,2026); s=split(p,2026); self.assertEqual(list(map(len,s.values())),[63,13,14]); self.assertEqual(len(set().union(*map(set,s.values()))),90)
    def test_run(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)/'run'; a,c=run(d); self.assertTrue(c['answer_consistency']); self.assertFalse(c['hint_retry_always_equal']); self.assertEqual(c['missing_questions'],0); self.assertFalse((d/'test'/'analysis.json').exists()); self.assertEqual(sum(x['questions'] for x in a.values()),1800)
            m=json.loads((d/'integrity.json').read_text(encoding="utf-8")); self.assertEqual(hashlib.sha256((d/'test'/'events.json').read_bytes()).hexdigest(),m['test']['sha256']['events.json'])
