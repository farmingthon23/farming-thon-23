import unittest
from step05.plan10 import plan,roster,counts
class Plan10(unittest.TestCase):
    def test_roster(self):
        people,parts=roster(2026); self.assertEqual(len(people),600); self.assertEqual(len(set().union(*map(set,parts.values()))),600); self.assertEqual(sum(map(len,parts.values())),600)
    def test_grade(self):
        p=plan(2026); self.assertEqual(p['grade_split'],{k:{1:n,2:n,3:n} for k,n in [('train',140),('calibration',30),('test',30)]})
    def test_schedule(self):
        p=plan(2026); self.assertEqual(len(p['schedule']),10); self.assertEqual(p['schedule'][:5],p['schedule'][5:]); self.assertEqual(p['planned_sessions'],12000)
    def test_block(self):
        self.assertIn('blocked',plan(2026)['status'])
