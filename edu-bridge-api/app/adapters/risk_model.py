"""서버 내부 전용. 합성 검산 자료만 처리하고 입력과 점수를 로그에 남기지 않는다."""
from pathlib import Path
from hashlib import sha256
from math import isfinite

MODEL = Path(__file__).resolve().parents[1]/'ml/step06/model'
DIGEST = '699e803edb13cd1b8dd9a45ffa13166162ce599e519a3f5f348e106f4ba2a4cd'
COLUMNS = ['first_error_rate','hint_rate','rt_median_ms','rt_std_ms']


def predict(session):
    # HTTP 요청 본문을 직접 넘기지 않는다. 고정된 로컬 검산 파일 전용이다.
    import json
    from ..ml.step06.strategies import infer, hold
    try:
        if not isinstance(session, dict) or session.get('synthetic') is not True:
            return hold('source_not_supported')
        meta = json.loads((MODEL/'metadata.json').read_text(encoding='utf-8'))
        if (sha256((MODEL/'model.joblib').read_bytes()).hexdigest() != DIGEST
                or meta['columns'] != COLUMNS or meta['version'] != 'step06-demo-v1'
                or meta['condition'] != [3,'seq_tap',1,'synthetic09',10,1]
                or meta['input_version'] != '0.2.0'):
            return hold('model_mismatch')
        result = infer(session)
        if result['valid'] and not isfinite(result['anomaly_score']):
            return hold('invalid_score')
        return result
    except Exception:
        return hold('inference_unavailable')
