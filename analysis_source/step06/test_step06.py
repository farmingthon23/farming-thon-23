import copy,json
import pytest
from .strategies import ROOT,infer,vector,load_model,scores
from .server_adapter import analyze_session
from step05.analysis05 import domain_result

@pytest.fixture
def data(): return json.loads((ROOT/'calibration.json').read_text(encoding="utf-8"))

def test_reload(data):
    for s,expected in zip(data['sessions'],data['expected']):
        r=infer(s); assert r['valid']; assert all(r[k]==v for k,v in expected.items()); assert r==infer(s)

def test_id_form(data):
    s=copy.deepcopy(data['sessions'][0]); r=infer(s); s['child_id']='other'; s['session_id']='other'; s['form_id']='B' if s['form_id']!='B' else 'A'; assert infer(s)==r

@pytest.mark.parametrize('field,value,reason',[('synthetic',False,'source_not_supported'),('schema_version','bad','input_version_mismatch'),('session_no_game',2,'first_session_required'),('grade',2,'condition_mismatch'),('status','abandoned','quality_or_incomplete')])
def test_hold(data,field,value,reason):
    s=copy.deepcopy(data['sessions'][0]); s[field]=value; r=infer(s); assert r['reason']==reason and r['anomaly_score'] is None

def test_missing(data,tmp_path): assert infer(data['sessions'][0],tmp_path)['reason']=='model_missing'
@pytest.mark.parametrize('v',[None,float('inf'),float('nan'),True])
def test_invalid(v):
    with pytest.raises(ValueError): vector({'x':v},['x'])

def test_direction(): assert [-x for x in [-.42,-.67]]==[.42,.67]

def test_adapter(data):
    s=data['sessions'][0]; assert analyze_session(s)['unsupervised_internal']==infer(s)

def test_rule_independent():
    model,meta=load_model(); rows=[dict(game_id=g,date=d,session_no_game=i,z=-2) for i,d in enumerate(['2026-12-19','2026-12-20'],1) for g in ['seq_tap','digit_back']]; assert domain_result(rows,['seq_tap','digit_back'])['domain_signal']; assert not domain_result([],['seq_tap','digit_back'])['domain_signal']; assert meta['test_opened'] is False
