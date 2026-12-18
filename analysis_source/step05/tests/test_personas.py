import unittest
from step05.persona_config import read_config,validate,for_game
class PersonaTests(unittest.TestCase):
    def setUp(self):
        self.p=read_config('personas.json')['personas']; self.g=read_config('games_test.json')['games']
    def test_nine(self): self.assertEqual(validate(self.p,self.g),{'count':9,'duplicates':0,'missing':[]})
    def test_duplicate(self):
        self.p[-1]=self.p[0]; self.assertRaises(ValueError,validate,self.p,self.g)
    def test_missing(self): self.assertRaises(ValueError,validate,self.p[:-1],self.g)
    def test_probability(self):
        self.p[0]['first_correct_probability']=[0,1.1]; self.assertRaises(ValueError,validate,self.p,self.g)
    def test_negative_time(self):
        self.p[0]['reaction_center_ms']=[-1,100]; self.assertRaises(ValueError,validate,self.p,self.g)
    def test_hint_forbidden(self):
        self.g[0]['hint_allowed']=False; self.assertRaises(ValueError,validate,self.p,self.g)
    def test_retry_forbidden(self):
        self.g[0]['retry_allowed']=False; self.assertRaises(ValueError,validate,self.p,self.g)
    def test_unknown_variant(self):
        self.p[0]['target']['variant_id']='Z'; self.assertRaises(ValueError,validate,self.p,self.g)
    def test_unknown_error(self):
        self.p[0]['target']['error']='personality'; self.assertRaises(ValueError,validate,self.p,self.g)
    def test_game_mask(self):
        p=for_game(self.p[0],self.g[1]); self.assertEqual(p['hint_probability'],[0,0]); self.assertEqual(p['retry_probability'],[0,0]); self.assertNotEqual(self.p[0]['hint_probability'],[0,0])
    def test_overlap(self):
        for g in (1,2,3):
            ps=[p for p in self.p if p['grade']==g]
            for k in ('first_correct_probability','reaction_center_ms'):
                self.assertLess(max(p[k][0] for p in ps),min(p[k][1] for p in ps))
    def test_no_iq(self):
        self.p[0]['iq']=100; self.assertRaises(ValueError,validate,self.p,self.g)
