import unittest,json,tempfile
from pathlib import Path
from copy import deepcopy
from analysis03.session_reader import read,normalize,kind
BASE=Path(__file__).resolve().parents[2]
class SessionTests(unittest.TestCase):
    def setUp(self): self.s=json.loads((BASE/'analyzer_samples/seq_tap_completed.session.json').read_text(encoding="utf-8"))
    def run_data(self,data):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.json'; p.write_text(json.dumps(data)); return read(p)
    def test_samples(self):
        for name,played,practice in [('seq_tap_completed',10,2),('seq_tap_abandoned',2,2),('rule_shift_with_switches',12,4)]:
            r=read(BASE/f'analyzer_samples/{name}.session.json')['sessions'][0]; self.assertTrue(r['valid'],r['errors']); self.assertEqual((r['recorded_evaluation_trials'],r['recorded_practice_trials']),(played,practice)); self.assertIsNone(r['grade_for_comparison'])
    def test_duplicate(self): self.assertEqual(self.run_data([self.s,self.s])['duplicates'],1)
    def test_conflict(self):
        t=deepcopy(self.s); t['level']=4; r=self.run_data([self.s,t]); self.assertEqual(r['valid_sessions'],0); self.assertEqual(len(r['conflicting_session_ids']),1)
    def test_date(self):
        self.s['started_at']='2026-12-18T15:10:00Z'; self.assertEqual(normalize(self.s)['korean_date'],'2026-12-19')
    def test_naive(self):
        self.s['started_at']='2026-12-18T15:10:00'; self.assertIn('timezone_missing',normalize(self.s)['warnings'])
    def test_partial(self):
        self.s['trials'].pop(); self.assertFalse(normalize(self.s)['valid'])
    def test_missing(self):
        del self.s['child_id']; self.assertIn('missing:child_id',normalize(self.s)['errors'])
    def test_unknown(self):
        self.s['game_id']='unknown'; self.assertIn('unsupported_game',normalize(self.s)['errors'])
    def test_trial_duplicate(self):
        self.s['trials'][1]['trial_no']=self.s['trials'][0]['trial_no']; self.assertIn('duplicate_trial_no',normalize(self.s)['errors'])
    def test_level(self):
        self.s['trials'][0]['level']=9; self.assertIn('trial_level_mismatch',normalize(self.s)['errors'])
    def test_alias(self):
        t=self.s['trials'][0]; t['first_attempt_correct']=t.pop('is_correct_first'); self.assertTrue(normalize(self.s)['valid']); t['is_correct_first']=not t['first_attempt_correct']; self.assertIn('first_correct_conflict',normalize(self.s)['errors'])
    def test_tags(self):
        t=self.s['trials'][-1]; t['error_type']=['unique_test','unique_test']; t['extra']['error_type']=['unique_test']; self.assertEqual(normalize(self.s)['error_tag_trial_counts']['unique_test'],1)
    def test_null_zero(self):
        t=self.s['trials'][0]; t['rt_ms']=0; t['rt_after_help_ms']=None; r=normalize(self.s)['trials'][0]; self.assertEqual(r['rt_ms'],0); self.assertIsNone(r['rt_after_help_ms'])
    def test_grade(self):
        self.assertEqual(normalize(self.s,{self.s['child_id']:2})['grade_for_comparison'],2); self.s['grade']=1; self.assertIn('account_grade_conflict',normalize(self.s,{self.s['child_id']:2})['errors'])
    def test_non_game(self):
        for d in [{'childId':'a','childGrade':1},{'cards':[]}]:
            with self.assertRaises(ValueError): kind(d)
    def test_legacy(self): self.assertEqual(read(BASE/'analysis03/sample.json')['format'],'legacy_events')
    def test_raw(self): self.assertEqual(read(BASE/'analyzer_samples/seq_tap_completed.events.json')['status'],'unsupported_for_analysis')
    def test_privacy(self):
        self.s['nickname']='test'; self.assertNotIn('nickname',normalize(self.s)['metadata'])
