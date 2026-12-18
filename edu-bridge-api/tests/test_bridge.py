import json
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.adapters.risk_model import predict
from app.adapters.guardian_repo import Context, authorized_context
from demo import create_demo, ROOT

URL = '/api/v1/feed/shortform'
BASE = dict(guideRatio=None, weights={}, minGuideGap=2)

class Bridge(unittest.TestCase):
    def setUp(self):
        self.sample = json.loads((ROOT/'tests/sample.json').read_text(encoding='utf-8'))

    def test_original(self):
        self.assertAlmostEqual(predict(self.sample)['anomaly_score'], .5196017429557876, places=12)

    def test_hold(self):
        for change in [dict(synthetic=False,app_version='0.1.0'),dict(grade=2),dict(level=2),dict(trials=[])]:
            self.assertIsNone(predict({**self.sample,**change})['anomaly_score'])

    def test_no_auth(self):
        client = TestClient(app)
        self.assertEqual(client.get('/health').json(), {'status':'ok'})
        self.assertEqual(client.get(URL+'?childId=demo-child&ratio=0.3').status_code,401)

    def test_options(self):
        for r in (None,.25,.30,.9):
            response = TestClient(create_demo(r)).get(URL+'?mode=Q1')
            self.assertEqual(response.json(),{**BASE,'guideRatio':r if r in (.25,.30) else None})
            self.assertIn('no-store',response.headers['cache-control'])

    def test_consent(self):
        demo = create_demo(.30)
        with patch('app.api.feed.risk_model.predict') as fn:
            for a,b in [(False,True),(True,False)]:
                demo.dependency_overrides[authorized_context] = lambda: Context(a,b,self.sample,.30)
                self.assertEqual(TestClient(demo).get(URL).json(),BASE)
            fn.assert_not_called()

    def test_failure(self):
        with patch('app.api.feed.risk_model.predict',side_effect=RuntimeError):
            self.assertEqual(TestClient(create_demo(.30)).get(URL).json(),BASE)

    def test_static(self):
        client = TestClient(create_demo())
        self.assertEqual(client.get('/parent/feed/').status_code,200)
        self.assertEqual(client.get('/app/ml/step06/model/model.joblib').status_code,404)
