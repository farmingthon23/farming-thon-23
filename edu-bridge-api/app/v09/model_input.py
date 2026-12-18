"""실제 기록의 모델 입력 준비. 합성 모델을 실제 아동 판정에 사용하지 않는다."""
from ..ml.step05.session_reader import normalize
from ..ml.step05.metrics08 import analyze_sessions
from ..ml.step05.analysis05 import features
from ..ml.step06.strategies import vector
from ..adapters.risk_model import COLUMNS

def prepare(session):
    row=normalize(session)
    metrics=analyze_sessions({'sessions':[row]})['sessions'][0]['metrics']
    if session.get('status')!='completed' or metrics is None:
        return {'status':'quality_hold','vector':None}
    try:
        values=vector(features(row,metrics),COLUMNS)
    except ValueError:
        return {'status':'feature_hold','vector':None}
    return {'status':'model_unapproved','vector':values}
