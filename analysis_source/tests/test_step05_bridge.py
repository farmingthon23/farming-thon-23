import json
from .conftest import build_client, make_settings, normal_session, post, SID
from step05.server_adapter import ENTRYPOINT, analyze_session
from step05.integration05 import tables
from step05.session_reader import normalize
from step05.metrics08 import analyze_sessions

def test_server_storage(tmp_path):
    c, app = build_client(make_settings(tmp_path, analysis_entrypoint=ENTRYPOINT))
    r=post(c,normal_session()); assert r.status_code==201, r.text
    assert r.json()['analysis']['pipeline']=='ok'
    a=json.loads(app.state.store.get_session(SID)['analysis_json'])
    assert a['metrics']['acc_first']['fraction']==.9
    assert a['feature_candidates']['rt_median_ms'] is None
    assert a['comparison_status']=='hold'
    assert 'feature_candidates' not in r.json()

def test_numeric_table():
    rows=[]
    for i in range(35):
        s=normal_session(child=f'synthetic-{i}'); s['level']=1
        s['level_result']['level']=1; s['level_result']['next_level']=2
        for t in s['trials']: t['level']=1
        r=normalize(s)
        a=analyze_sessions({'sessions':[r]})['sessions'][0]
        assert a['metrics'] is not None, a
        m=a['metrics']; m['hint_rate']={'fraction':i/35,'denominator':35}
        rows.append(('train',s['child_id'],r,m))
    out=tables(rows); assert len(out)==1
    assert out[0]['ready'] and len(out[0]['numeric_rows'])==35

def test_history_from_step17_store(tmp_path):
    from step05.db_bridge import analyze_history
    c, app = build_client(make_settings(tmp_path, analysis_entrypoint=ENTRYPOINT))
    s = normal_session()
    assert post(c,s).status_code == 201
    assert post(c,s).status_code == 200
    result = analyze_history(app.state.store,s['child_id'])
    assert len(result['sessions']) == 1
    assert result['progress']['sessions'] == 1
    assert result['comparison_status'] == 'hold'
    assert analyze_history(app.state.store,'missing')['sessions'] == []
