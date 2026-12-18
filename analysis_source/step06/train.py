"""21번: 기존 생성기와 20번 입력표를 사용한 별도 합성 시연."""
import json, hashlib, platform
import numpy as np
import sklearn, joblib
from sklearn.ensemble import IsolationForest
from step05.generator09 import generate
from step05.session_reader import normalize
from step05.metrics08 import analyze_sessions
from step05.integration05 import tables
from .strategies import ROOT,VERSION,OPTIONS,scores,extract,vector

def main():
    # 기존 시험 집합은 열지 않는다. 별도 시드로 학습/조정 자료 생성.
    rows=[]; calibration=[]
    for part,seed,copies in [('train',23061,20),('calibration',23062,2)]:
        sessions,_=generate(seed,copies,schedule=[['seq_tap']]);
        for s in sessions:
            if s['grade']!=3: continue
            r=normalize(s); a=analyze_sessions({'sessions':[r]})['sessions'][0]
            if a['metrics'] is not None:
                rows.append((part,s['child_id'],r,a['metrics']))
                if part=='calibration': calibration.append(s)
    table=next(t for t in tables(rows) if t['condition'][-1]==1 and t['ready'])
    train=[r for r in table['numeric_rows'] if r['part']=='train']; cal=[r for r in table['numeric_rows'] if r['part']=='calibration']; ids=[r['child_id'] for r in train+cal]
    x=[r['vector'] for r in train]; y=[r['vector'] for r in cal]
    assert len(ids)==len(set(ids)) and len(x)>=30 and len(y)>=1 and len(set(map(tuple,x)))>=2
    model=IsolationForest(**OPTIONS).fit(x); result=scores(model,y)
    assert result==scores(IsolationForest(**OPTIONS).fit(x),y)
    ROOT.mkdir(exist_ok=True); path=ROOT/'model.joblib'; joblib.dump(model,path)
    meta=dict(version=VERSION,condition=table['condition'],columns=table['schema']['columns'],units=table['units'],schema=table['schema'],input_version='0.2.0',train_children=len(x),calibration_children=len(y),options=OPTIONS,python=platform.python_version(),numpy=np.__version__,sklearn=sklearn.__version__,joblib=joblib.__version__,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),source='synthetic_only',test_opened=False,distinct_vectors=len(set(map(tuple,x))))
    (ROOT/'metadata.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
    (ROOT/'calibration.json').write_text(json.dumps({'sessions':calibration,'expected':result,'ids':[r['child_id'] for r in cal]},indent=2),encoding='utf8')
    print(json.dumps(meta,indent=2))
if __name__=='__main__': main()
