import unittest,json
from step05.integration05 import motor_checked,result_json,tables
class Integration(unittest.TestCase):
 def test_motor_only(self):
  v,r=motor_checked({'rt_rel':2,'acc_first':.8},150,dict(status='provisional',median=100,mad=10)); self.assertEqual(v,{'rt_rel':None,'acc_first':.8}); self.assertEqual(r,'motor_above_reference')
 def test_missing_motor(self):
  self.assertIsNone(motor_checked({'switch_cost_ms':-5},None,{'status':'insufficient'})[0]['switch_cost_ms'])
 def test_hold(self):
  r=result_json('anon',[],{},'v','date'); self.assertEqual(r['overall_level'],'hold'); self.assertEqual(len(r['hold_reasons']),5); self.assertEqual(len(r['domains']),5); json.dumps(r,allow_nan=False)
 def test_empty_tables(self): self.assertEqual(tables([]),[])
 def test_report(self):
  with open(__import__('pathlib').Path(__file__).resolve().parents[1] / 'report05.json',encoding='utf8') as f:r=json.load(f)
  self.assertFalse(r['test_opened']); self.assertFalse(r['model_training']); self.assertTrue(r['model_tables'])
  for t in r['model_tables']:
   for row in t['numeric_rows']: self.assertEqual(len(row['vector']),len(t['schema']['columns'])); self.assertNotEqual(row['part'],'test')
