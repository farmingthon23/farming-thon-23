import json, unittest
from pathlib import Path
from fastapi.testclient import TestClient
from app.v09.server import create, WEB
from app.v09.constants import GAME_DOMAIN

class DeploymentAndCatalog(unittest.TestCase):
    def test_public_pwa_and_private_api(self):
        with TestClient(create(final=True)) as c:
            for name in ('manifest.json','sw.js'):
                r=c.get('/'+name)
                self.assertEqual(r.status_code,200)
                self.assertIn('no-store',r.headers['cache-control'])
            self.assertNotIn('cache.put',c.get('/sw.js').text)
            self.assertEqual(c.get('/api/v1/auth/session').status_code,401)
    def test_catalog(self):
        with TestClient(create(final=True)) as c:
            for name in ('institutions','supports','districts'):
                r=c.get('/data/'+name+'.json'); self.assertEqual(r.status_code,200)
                rows=r.json(); self.assertTrue(rows)
                key='district' if name=='districts' else 'id'
                self.assertEqual(len(rows),len({x[key] for x in rows}))
    def test_game_inventory(self):
        games=sorted(p.name for p in (WEB/'child/games').glob('g[0-9][0-9]') if (p/'index.html').is_file())
        self.assertEqual(games,[f'g{i:02}' for i in range(1,len(GAME_DOMAIN)+1)])
