import pytest
from app.store import SqliteStore
from edu_api16.score_crypto import KeyRing
from guardian_signup.ports import SupportScoreInput
from .recommend import *
from .service import *

def cards():
    return [dict(id=f'{kind}-{i}',type=kind,title='합성 카드',summary='개발 전용',regionCode='seoul-gangnam',tags=['demo'],targetUrl='https://example.org/',institutionName='가상 기관',secret=123) for kind in DEMO_TYPES for i in range(25)]
@pytest.mark.parametrize('s,p,q',[(True,True,'Q1'),(False,True,'Q2'),(True,False,'Q3'),(False,False,'Q4'),(None,False,None),(False,None,None)])
def test_quadrant(s,p,q): assert quadrant(s,p)==q

def test_boundary(): assert [high(x,2) for x in (1.99,2,2.01,None,float('nan'))]==[False,True,True,None,None]
def test_duplicate_tags():
    calc=DemoCalculator(); assert calc.compute(SupportScoreInput('selected',('voucher','care_gap','voucher')))==calc.compute(SupportScoreInput('selected',('care_gap','voucher')))
    assert calc.compute(SupportScoreInput('none_selected',())).value is None
@pytest.mark.parametrize('mode,n',[('Q1',6),('Q2',5)])
def test_ratio(mode,n):
    result=order_cards(cards(),'seoul-gangnam',mode); assert len(result)==20 and len({c['id'] for c in result})==20
    assert sum(c['type']=='demo_bridge' for c in result)==n
    assert developer_feed(result,mode)['cards']==public_feed(result)['cards']
    assert all(set(c)==set(KEYS) for c in result)
@pytest.mark.parametrize('mode,kind',[('Q3','demo_free'),('Q4','local_edu'),(None,'local_edu')])
def test_priority(mode,kind): assert order_cards(cards(),'seoul-gangnam',mode)[0]['type']==kind

def test_short():
    assert order_cards(cards(),'seoul-gangnam','Q3',short_opt_in=True)[0]['type']=='demo_short'
    assert order_cards(cards(),'seoul-gangnam','Q3')[0]['type']=='demo_free'
def test_empty_shortage():
    assert public_feed(order_cards([],'seoul-gangnam','Q1'))=={'cards':[]}
    c=cards()[0]; assert len(order_cards([c,c],'seoul-gangnam','Q1'))==1
    assert not order_cards([c],'other','Q1')
def test_invalid():
    with pytest.raises(ValueError): developer_feed([],'Q5')
    with pytest.raises(ValueError): order_cards([], 'x','Q5')
def test_report(): assert observation_report({'secret':1})['hint_resolved_count'] is None and 'secret' not in observation_report({'secret':1})
def test_encrypted_flow():
    import os
    store=SqliteStore(':memory:'); ring=KeyRing({'test':os.urandom(32)},'test'); service=demo_signup(store,ring)
    body=dict(nickname='demo',regionCode='seoul-gangnam',childId='demo-child',childGrade=3,supportTags=['voucher','care_gap'],consentSigned=True)
    assert set(service.handle('demo-parent',body).public_response())=={'status'}
    row=store.get_support_score_row('demo-child','demo-parent'); assert row['score_ct'] and row['rule_version']==VERSION
    inf=dict(valid=True,model_version='step06-demo-v1',anomaly_score=.7)
    args=(store,ring,'demo-parent','demo-child',inf)
    assert internal_mode(*args,consent=True,support_boundary=2,pattern_boundary=.5)=='Q1'
    assert internal_mode(*args,consent=False,support_boundary=2,pattern_boundary=.5) is None
    assert internal_mode(*args,consent=True) is None
    body['supportTags']=['voucher']; service.handle('demo-parent',body)
    assert internal_mode(*args,consent=True,support_boundary=2,pattern_boundary=.5)=='Q2'
    with pytest.raises(PermissionError): feed_for(store,'other','demo-child',cards(),'seoul-gangnam')
    assert set(feed_for(store,'demo-parent','demo-child',cards(),'seoul-gangnam','Q2',True))=={'cards'}

def test_mock_http():
    from fastapi.testclient import TestClient
    from .mock_api import create_mock_app
    store=SqliteStore(':memory:'); store.add_child_link('parent','child',3)
    app=create_mock_app(store,lambda r:r.headers.get('x-demo-user'),cards(),lambda g:'seoul-gangnam',lambda g,c:'Q1',lambda g,c:True)
    client=TestClient(app)
    assert client.get('/demo/feed/child').status_code==401
    assert client.get('/demo/feed/child',headers={'x-demo-user':'other'}).status_code==403
    response=client.get('/demo/feed/child?mode=Q5',headers={'x-demo-user':'parent'}).json()
    assert response==public_feed(order_cards(cards(),'seoul-gangnam','Q1'))
