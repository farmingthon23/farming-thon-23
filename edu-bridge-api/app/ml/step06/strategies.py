"""개발용 모델: 공개 응답에 포함하지 않는다."""
import json, math, hashlib
from pathlib import Path
import numpy as np
import sklearn, joblib
from ..step05.session_reader import normalize
from ..step05.metrics08 import analyze_sessions
from ..step05.analysis05 import features

ROOT=Path(__file__).parent/'model'
VERSION='step06-demo-v1'
OPTIONS=dict(n_estimators=100,max_samples='auto',contamination='auto',random_state=23,n_jobs=1)

def extract(session):
    # 합성 자료와 실제 기록을 섞지 않는다.
    if session.get('synthetic') is not True: return None
    r=normalize(session); a=analyze_sessions({'sessions':[r]})['sessions'][0]
    if a['metrics'] is None or session.get('status')!='completed' or session.get('session_no_game')!=1: return None
    d=r['metadata']; count=sum(not t['is_practice'] for t in r['trials'])
    return [d['grade'],d['game_id'],d['level'],d['app_version'],count,1],features(r,a['metrics'])

def vector(values,columns):
    v=[values.get(k) for k in columns]
    if not v or any(type(x) not in (int,float) or not math.isfinite(x) for x in v): raise ValueError('invalid_features')
    return v

def scores(model,x):
    x=np.asarray(x,dtype=float); raw=model.score_samples(x); pred=model.predict(x)==-1
    if not np.array_equal(pred,model.decision_function(x)<0): raise ValueError('prediction_mismatch')
    return [dict(raw_score=float(r),anomaly_score=float(-r),unusual_pattern=bool(p)) for r,p in zip(raw,pred)]

def load_model(root=ROOT):
    # 로컬에서 직접 생성한 신뢰 가능한 파일만 읽는다. 해시는 손상 검사이며 서명은 아니다.
    root=Path(root); meta=json.loads((root/'metadata.json').read_text(encoding="utf-8")); path=root/'model.joblib'
    if meta['sklearn']!=sklearn.__version__ or meta['numpy']!=np.__version__: raise ValueError('version_mismatch')
    if hashlib.sha256(path.read_bytes()).hexdigest()!=meta['sha256']: raise ValueError('model_hash_mismatch')
    return joblib.load(path),meta

def hold(reason):
    return dict(raw_score=None,anomaly_score=None,unusual_pattern=None,valid=False,reason=reason,model_version=None,classification_status='hold')

def infer(session,root=ROOT):
    if session.get('synthetic') is not True: return hold('source_not_supported')
    if not (Path(root)/'metadata.json').exists(): return hold('model_missing')
    try: model,meta=load_model(root)
    except (ValueError,OSError,KeyError): return hold('model_unavailable')
    if session.get('schema_version')!=meta['input_version']: return hold('input_version_mismatch')
    if session.get('session_no_game')!=1: return hold('first_session_required')
    item=extract(session)
    if item is None: return hold('quality_or_incomplete')
    condition,values=item
    if condition!=meta['condition']: return hold('condition_mismatch')
    try: v=vector(values,meta['columns'])
    except ValueError: return hold('invalid_features')
    return dict(**scores(model,[v])[0],valid=True,reason=None,model_version=meta['version'],classification_status='hold',used_sessions=1,observed_values=dict(zip(meta['columns'],v)))
