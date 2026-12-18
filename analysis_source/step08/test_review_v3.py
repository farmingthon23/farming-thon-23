import pytest
from .verified import DemoPolicy, feed_with_audit
from .recommend import order_cards
from .test_step08 import cards

@pytest.mark.parametrize('args',[(float('nan'),.5,7),(2,float('inf'),7),(4,.5,7),(2,1.1,7),(2,.5,0),(2,.5,True),(True,.5,7)])
def test_invalid_policy(args):
    with pytest.raises(ValueError): DemoPolicy(*args)

def test_empty_audit():
    _,audit=feed_with_audit([], 'seoul-gangnam','Q1')
    assert audit['reason']=='empty_catalog' and audit['actual_ratio'] is None

def test_blank_id_and_url():
    c=cards()[0]
    assert not order_cards([dict(c,id='  '),dict(c,targetUrl='https://example.org/a b')], 'seoul-gangnam','Q4')
