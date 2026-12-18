import pytest
from .evaluate import auc,fixed_errors

def test_separated(): assert auc([0,0,1,1],[.1,.2,.8,.9])==1

def test_tied(): assert auc([0,0,1,1],[.5]*4)==.5

def test_single_class(): assert auc([0,0],[.1,.2]) is None

def test_reversed(): assert auc([0,0,1,1],[.9,.8,.2,.1])==0

@pytest.mark.parametrize('scores',[[True,False],[float('nan'),.2],[float('inf'),.2],[.1]])
def test_invalid(scores):
    with pytest.raises(ValueError): auc([0,1],scores)

def test_confusion(): assert fixed_errors([0,0,1,1],[0,1,0,1])==dict(tn=1,fp=1,fn=1,tp=1)
