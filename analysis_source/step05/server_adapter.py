"""서버 검증을 통과한 한 판의 지표만 저장한다. 누적 판정은 별도 배치 작업이다."""
from analysis03.adapter import analyze_session as analyze03
from .session_reader import normalize
from .metrics08 import analyze_sessions
from .analysis05 import features
from .integration05 import motor_checked

ENTRYPOINT = 'step05.server_adapter:analyze_session'

def analyze_session(session):
    r = normalize(session)
    a = analyze_sessions({'sessions':[r]})['sessions'][0]
    m = a['metrics']
    values = None
    if m is not None:
        values, _ = motor_checked(features(r,m), r['metadata'].get('motor_baseline_ms'), {'status':'insufficient'})
    return {**analyze03(session), 'norm_version':'step05/server-v1', 'input_valid':r['valid'],
            'quality':a['quality'], 'metrics':m, 'feature_candidates':values,
            'comparison_status':'hold', 'hold_reasons':['validated_norm_and_history_required'],
            'model_training':False}
