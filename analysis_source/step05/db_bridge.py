"""17번 저장 기록을 읽는 내부 배치 연결부. 공개 API나 원본 DB를 변경하지 않는다."""
from analysis03.progress import recompute_progress
from .server_adapter import analyze_session


def analyze_history(store, child_id):
    raw = store.list_session_json(child_id)
    if any(s.get('child_id') != child_id for s in raw):
        raise ValueError('child_id mismatch')
    unique = {s['session_id']: s for s in raw}
    records = list(unique.values())
    return {'child_id': child_id, 'progress': recompute_progress(records),
            'sessions': [{'session_id': s['session_id'], 'analysis': analyze_session(s)} for s in records],
            'comparison_status': 'hold', 'hold_reasons': ['validated_norm_and_questionnaire_required'],
            'model_training': False}
