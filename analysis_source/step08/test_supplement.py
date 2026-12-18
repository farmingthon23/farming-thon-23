import pytest
from .recommend import *
from .verified import feed_with_audit, verified_mode, DemoPolicy
from .test_step08 import cards
from app.store import SqliteStore
from datetime import datetime, timezone

@pytest.mark.parametrize('mode,n',[('Q1',6),('Q2',5)])
def test_audit(mode,n):
    public,audit=feed_with_audit(cards(),'seoul-gangnam',mode)
    assert set(public)=={'cards'} and audit['bridge_count']==n and audit['reason'] is None
    _,audit=feed_with_audit([c for c in cards() if c['type']!='demo_bridge'],'seoul-gangnam',mode)
    assert audit['reason']=='card_mix_shortage'

def test_catalog_guards():
    c=cards()[0]; bad=[dict(c,id='bad1',targetUrl='https://['),dict(c,id='bad2',targetUrl='https://evil.org/'),dict(c,id='bad3',tags=['voucher']),dict(c,id='bad4',tags=['unknown'])]
    assert order_cards(bad+[c,c],'seoul-gangnam','Q4',allowed_hosts={'example.org'},allowed_tags={'demo'})==public_feed([c])['cards']

def test_boundaries():
    assert high(2,2,False) is False and high(2,True) is None

def test_source_guard():
    store=SqliteStore(':memory:'); store.add_child_link('parent','child',3)
    now=datetime.now(timezone.utc); policy=DemoPolicy(2,.5,7)
    for session in (None,{'child_id':'other','synthetic':True},{'child_id':'child','synthetic':False}):
        assert verified_mode(store,None,'parent','child',session,policy,now,True) is None
    with pytest.raises(PermissionError): verified_mode(store,None,'other','child',{},policy,now,True)

def test_verified_encrypted_end_to_end():
    import json, os
    from step06.strategies import ROOT, infer
    from .service import demo_signup
    from edu_api16.score_crypto import KeyRing
    session=json.loads((ROOT/'calibration.json').read_text(encoding='utf-8'))['sessions'][0]
    child=session['child_id']; now=datetime.fromisoformat(session['started_at'].replace('Z','+00:00'))
    store=SqliteStore(':memory:'); ring=KeyRing({'test':os.urandom(32)},'test')
    body=dict(nickname='demo',regionCode='seoul-gangnam',childId=child,childGrade=session['grade'],supportTags=['voucher','care_gap'],consentSigned=True)
    signup=demo_signup(store,ring); signup.handle('parent',body)
    policy=DemoPolicy(2,infer(session)['anomaly_score'],7)
    assert verified_mode(store,ring,'parent',child,session,policy,now,True)=='Q1'
    body['supportTags']=['voucher']; signup.handle('parent',body)
    assert verified_mode(store,ring,'parent',child,session,policy,now,True)=='Q2'
    assert verified_mode(store,ring,'parent',child,session,policy,now,False) is None
    body['childGrade']=2; signup.handle('parent',body)
    assert verified_mode(store,ring,'parent',child,session,policy,now,True) is None
