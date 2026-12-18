import unittest, random
from step05.preprocessor import preprocess
from step05.statistics_analyzer import analyze, summarize
from step05.feature_extractor import extract

def event(i,q,kind='answer',sid='S1',**kw):
    return dict(event_id=f'{sid}-{i}',order=i,child_id='TEST',grade='1',game_id='DEMO',game_type='A',difficulty='demo',measurement='demo-v1',session_id=sid,question_id=q,kind=kind,practice=False,status='completed',correct=True,reaction_ms=1000)|kw

def sample():
    return [event(1,'Q1',correct=False),event(2,'Q1','hint'),event(3,'Q1',correct=False),event(4,'Q1'),event(5,'Q2',correct=False),event(6,'Q3'),event(7,'Q4'),event(8,'Q5')]

class Audit(unittest.TestCase):
    def test_rates(self):
        r=summarize(sample()); self.assertEqual((r['question_count'],r['answer_count']),(5,7))
        for k,n,d,p in [('first_wrong_rate',2,5,40),('hint_rate',1,5,20),('retry_rate',1,5,20),('final_success_rate',4,5,80)]:
            self.assertEqual(r[k],dict(numerator=n,denominator=d,percent=p,fraction=n/d))
    def test_time(self):
        r=summarize([event(i,str(i),reaction_ms=i*1000) for i in (1,2,3)]); self.assertEqual(r['median_ms'],2000); self.assertAlmostEqual(r['population_sd_ms'],816.496580927726)
    def test_errors(self):
        r=summarize([event(i,'Q','error',sid=s,error_type='order') for i,s in [(1,'A'),(2,'A'),(1,'B'),(1,'C')]]); self.assertEqual(r['error_counts'],{'order':4}); self.assertEqual(r['error_session_counts'],{'order':3}); self.assertEqual(r['repeated_error_types'],1)
    def test_duplicate(self):
        x=sample(); p=preprocess(x+[x[0]]); self.assertEqual(len(p['events']),8); self.assertEqual(p['excluded'],['duplicate'])
    def test_conflict(self):
        x=sample(); p=preprocess(x+[x[0]|{'correct':True}]); self.assertEqual(p['excluded'].count('conflict'),2); self.assertEqual(len(p['events']),7)
    def test_practice(self):
        p=preprocess(sample()+[event(9,'P',practice=True)]); self.assertEqual(len(p['events']),8)
    def test_abort(self):
        r=analyze(preprocess(sample()+[event(1,'Q',sid='S2',status='aborted')])); self.assertEqual(r['aborted_sessions'],['S2']); self.assertEqual(r['groups'][0]['question_count'],5); self.assertEqual(r['sessions']['S2']['status'],'aborted')
    def test_shuffle(self):
        x=sample(); a=analyze(preprocess(x)); random.Random(3).shuffle(x); self.assertEqual(a,analyze(preprocess(x)))
    def test_missing_zero(self):
        r=summarize([event(1,'A','shown'),event(2,'B',reaction_ms=None),event(3,'C',reaction_ms=0)]); self.assertEqual((r['no_first_answer'],r['missing_first_time'],r['median_ms']),(1,1,0))
    def test_empty(self):
        r=summarize([]); self.assertIsNone(r['first_wrong_rate']['fraction']); self.assertIsNone(r['population_sd_ms'])
    def test_invalid_time(self):
        self.assertEqual(preprocess([event(1,'Q',reaction_ms=-1)])['excluded'],['invalid_answer'])
    def test_features(self):
        r=extract(analyze(preprocess(sample())))[0]['features']; self.assertEqual(r['first_wrong_rate'],.4); self.assertNotIn('child_id',r)
