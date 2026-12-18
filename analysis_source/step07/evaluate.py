"""23번: 고정 모델 검산. 독립 정답표 없이는 최종 시험을 열지 않는다."""
import json
from pathlib import Path
from sklearn.metrics import roc_auc_score, confusion_matrix
from step06.strategies import load_model, infer, ROOT
from step05.generator09 import generate

OUT=Path(__file__).parent

def auc(labels, values):
    # 연속 점수만 허용하고 한 클래스인 경우 계산하지 않는다.
    import math
    if len(labels)!=len(values) or any(x not in (0,1) for x in labels): raise ValueError('invalid_labels')
    if any(type(x) not in (float,int) or not math.isfinite(x) for x in values): raise ValueError('invalid_scores')
    return float(roc_auc_score(labels,values)) if set(labels)=={0,1} else None

def fixed_errors(labels, predictions):
    tn,fp,fn,tp=confusion_matrix(labels,predictions,labels=[0,1]).ravel()
    return dict(tn=int(tn),fp=int(fp),fn=int(fn),tp=int(tp))

def main():
    model,meta=load_model()
    # 기존 학습/조정 생성 시드로 ID만 복원한다. 시험 데이터는 읽지 않는다.
    groups={}
    for part,seed,n in [('train',23061,20),('calibration',23062,2)]:
        rows,_=generate(seed,n,schedule=[['seq_tap']]); groups[part]={s['child_id'] for s in rows if s['grade']==3}
    assert not groups['train'] & groups['calibration']
    assert len(groups['train'])==meta['train_children'] and len(groups['calibration'])==meta['calibration_children']
    assert not set(meta['columns']) & {'child_id','persona_code','label','scenario','grade'}
    calibration=json.loads((ROOT/'calibration.json').read_text(encoding="utf-8"))
    assert set(calibration['ids'])==groups['calibration']
    assert all(all(infer(s)[k]==v for k,v in expected.items()) for s,expected in zip(calibration['sessions'],calibration['expected']))
    # 빠르고 정확한 합성 사례는 기능 확인에만 사용한다. 평가 정답으로 쓰지 않는다.
    rows,_=generate(23073,1,schedule=[['seq_tap']],force=lambda g,d,q:True)
    s=next(s for s in rows if s['grade']==3)
    for t in s['trials']: t['rt_ms']=150
    probe=infer(s)
    report=dict(question='첫 한 판의 사전 정의된 합성 사례 구분 가능성',condition=meta['condition'],columns=meta['columns'],model_sha256=meta['sha256'],threshold=float(-model.offset_),score_direction='higher_is_more_unusual',train_children=len(groups['train']),calibration_children=len(groups['calibration']),train_calibration_overlap=0,unit_auc_separated=auc([0,0,1,1],[.1,.2,.8,.9]),unit_auc_tied=auc([0,0,1,1],[.5]*4),unit_auc_one_class=auc([0,0],[.1,.2]),unit_confusion=fixed_errors([0,0,1,1],[0,1,0,1]),fast_accurate_probe=probe,final_auc=None,target_auc=.8,test_opened=False,test_positive=None,test_negative=None,test_held=None,reason='no independently predefined evaluation label table matching fixed first-session model',coverage='only grade 3 seq_tap level 1',real_data='not evaluated')
    (OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8'); print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
