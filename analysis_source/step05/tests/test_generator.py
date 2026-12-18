import unittest
from collections import defaultdict
from step05.synthetic_generator import generate, contrasts
from step05.preprocessor import preprocess
from step05.statistics_analyzer import analyze
from step05.feature_extractor import extract

class GeneratorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.raw,cls.ev=generate()
    def test_single(self):
        r,e=generate(single=True); a=analyze(preprocess(r)); self.assertEqual(len(a['sessions']),1); self.assertEqual(sum(x['question_count'] for x in a['sessions'].values()),10); self.assertFalse(a['excluded'])
    def test_counts(self):
        a=analyze(preprocess(self.raw)); self.assertEqual(len(a['sessions']),18); self.assertEqual(sum(x['question_count'] for x in a['sessions'].values()),180); self.assertEqual(len({r['child_id'] for r in self.raw}),9); self.assertFalse(a['excluded']); self.assertEqual(len(extract(a)),9)
    def test_reproducible(self):
        self.assertEqual(generate(),(self.raw,self.ev)); self.assertNotEqual(generate(2027), (self.raw,self.ev))
    def test_privacy(self):
        for r in self.raw: self.assertFalse(set(r)&{'persona_code','settings','answer_key','iq','behavior'}); self.assertEqual(r['variant_id'],'A')
        self.assertEqual(len({p['persona_code'] for p in self.ev['people']}),9)
    def test_answers(self):
        for r in self.raw:
            if r['kind']=='answer': self.assertEqual(r['correct'],r['submitted']==self.ev['answer_key'][r['session_id']+'/'+r['question_id']]); self.assertGreaterEqual(r['reaction_ms'],0)
    def test_sequence(self):
        qs=defaultdict(list); ss=defaultdict(list)
        for r in self.raw: qs[r['session_id'],r['question_id']].append(r); ss[r['session_id']].append(r)
        for records in ss.values():
            self.assertEqual([r['order'] for r in records],list(range(1,len(records)+1))); self.assertEqual([r['elapsed_ms'] for r in records],sorted(r['elapsed_ms'] for r in records))
        for records in qs.values():
            self.assertEqual(records[0]['kind'],'shown'); answers=[r for r in records if r['kind']=='answer']; self.assertIn(len(answers),(1,2)); self.assertEqual(sum(r['kind']=='error' for r in records),sum(not r['correct'] for r in answers));
            if len(answers)==2: self.assertFalse(answers[0]['correct'])
    def test_common_problems(self):
        keys=defaultdict(set)
        for p in self.ev['people']:
            self.assertEqual(len(p['days']),2)
            for d in p['days']:
                for q in range(1,11): keys[d['day'],q].add(tuple(self.ev['answer_key'][f"{d['session_id']}/Q{q}"]))
        self.assertTrue(all(len(v)==1 for v in keys.values()))
    def test_contrasts(self):
        r,k=contrasts(); a=analyze(preprocess(r)); self.assertFalse(a['excluded']); slow=a['sessions']['contrast-0']; fast=a['sessions']['contrast-1']; self.assertEqual(slow['first_wrong_rate']['fraction'],0); self.assertEqual(slow['median_ms'],5000); self.assertEqual(fast['first_wrong_rate']['fraction'],.8); self.assertEqual(fast['median_ms'],300); self.assertEqual(fast['retry_rate']['numerator'],2); self.assertEqual(fast['hint_rate']['numerator'],1)
