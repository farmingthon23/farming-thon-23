"""개발용 비교 기준, 반복 규칙, 입력 후보. 실제 아동 평가 및 모델 학습 금지."""
import json, math
from pathlib import Path
from collections import defaultdict, Counter
from statistics import median, mean, pstdev
from datetime import datetime, timezone
from .session_reader import read, DOMAINS
from .metrics08 import analyze_sessions
from .quality07 import C

REVERSE={'commission_rate','persev_rate','rt_rel','switch_cost_ms'}
VERSION='provisional-05.1'

def norm(values):
    # 한 아동의 반복 판은 먼저 대표값으로 축약한다.
    v=[mean(x) for x in values.values() if x]; m=median(v) if v else None
    mad=median(abs(x-m) for x in v) if v else None
    return dict(n=len(v),median=m,mad=mad,status='insufficient' if len(v)<30 else 'zero_mad' if not mad else 'provisional')

def zscore(x,n,name):
    if x is None or n.get('status')!='provisional': return None
    return (x-n['median'])/(1.4826*n['mad'])*(-1 if name in REVERSE else 1)

def label(z):
    return 'hold' if z is None else 'normal' if z>-.7 else 'borderline' if z>-1 else 'signal' if z>-1.5 else 'strong_signal'

def progress(rows):
    # 미래 회차를 참조하지 않고 현재까지 통과한 최고 단계만 계산한다.
    reached=0; ready=True; counts=Counter(); clears={}; completed=abandoned=0; out={}
    for i,r in enumerate(sorted(rows,key=lambda r:r['session_no_game']),1):
        ready=ready and r['session_no_game']==i and not r['input_errors'] and not r['pass_mismatch']
        completed+=r['status']=='completed'; abandoned+=r['status']=='abandoned'
        if r['status']=='completed':
            counts[r['level']]+=1
            if r['recorded_passed'] and r['recomputed_passed']:
                reached=max(reached,r['level']); clears.setdefault(r['level'],counts[r['level']])
        out[r['session_no_game']]=dict(level_reached=reached if ready else None,runs_to_clear=dict(clears) if ready else None,completed=completed,abandoned=abandoned)
    return out

def domain_result(rows,games):
    days=defaultdict(dict)
    for r in sorted(rows,key=lambda x:x['session_no_game']):
        if r['game_id'] in games and r['z'] is not None: days[r['date']][r['game_id']]=r['z']
    comparable=[list(v.values()) for v in days.values() if set(v)==set(games)]
    signals=sum(max(v)<=-1 or (min(v)<=-1.5 and max(v)<=-.7) for v in comparable)
    return dict(signal_days=signals,domain_signal=signals>=2,insufficient_data=len(comparable)<2)

def overall(domains):
    if any(d['insufficient_data'] for d in domains): return 'hold'
    s=[d for d in domains if d['domain_signal']]; n=len(s)
    if n>=3:return 'refer_assessment'
    if n==2:
        p=[d.get('parent_match') for d in s]
        return 'refer_assessment' if p==[True,True] else 'watch_closely' if p==[False,False] else 'hold'
    return 'watch_closely' if n else 'keep_observing'

def features(r,m):
    # 모델 후보 숫자만 허용; 가입 정보와 ID는 입력에서 제외.
    t=[x for x in r['trials'] if not x['is_practice']]; rt=[x['rt_ms'] for x in t if x.get('rt_ms') is not None and x['rt_ms']>=150]
    a=m['acc_first']; f={'first_error_rate':None if a['fraction'] is None else 1-a['fraction'],'rt_median_ms':median(rt) if rt else None,'rt_std_ms':pstdev(rt) if rt else None}
    for k in ('hint_rate','retry_rate','commission_rate','omission_rate','hit_rate','persev_rate','switch_cost_ms','balanced_acc','fa_per_trial'):
        if k in m: f[k]=m[k].get('fraction') if isinstance(m[k],dict) else m[k]
    return f

def run():
    from .supplement05 import coverage18, form_stats, domain19, schema20
    from .integration05 import motor_checked, result_json, tables
    import argparse
    parser=argparse.ArgumentParser(); parser.add_argument("--root",type=Path,default=Path(__file__).parent/"runs/check10"); parser.add_argument("--output",type=Path,default=Path("report05.json")); args=parser.parse_args()
    root=args.root; split=json.loads((root/'small_split.json').read_text(encoding="utf-8")); assert sum(map(len,split.values()))==len(set().union(*map(set,split.values())))
    rows=[]; histories=defaultdict(list)
    for part in ('train','calibration'):
        for child in split[part]:
            data=read(root/part/(child+'.json')); result=analyze_sessions(data)
            for r,a in zip(data['sessions'],result['sessions']):
                q=a['quality']; m=r['metadata']; histories[part,child,m['game_id']].append(q)
                if a['metrics'] is not None: rows.append((part,child,r,a['metrics']))
    motor=coverage18(rows)["motor_norms"]; cells=defaultdict(list); vals=defaultdict(lambda:defaultdict(list)); prog=defaultdict(dict); timelines={k:progress(v) for k,v in histories.items()}
    for part,child,r,m in rows:
        d=r['metadata']; k=(d['grade'],d['game_id'],d['level']);
        if part=='train':
            cells[k].append((child,d['form_id'],m['primary_value']));
            for name in set([m['primary_name'],'rt_rel','persev_rate']):
                x=m.get(name); x=x.get('fraction') if isinstance(x,dict) else x
                x=motor_checked({name:x},d.get('motor_baseline_ms'),motor[d['grade']])[0][name]
                if x is not None: vals[k,name][child].append(x)
            p=timelines[part,child,d['game_id']][d['session_no_game']]['level_reached']
            if p is not None: prog[d['game_id'],d['session_no_game']][child]=[p]
    norms={k:norm(v) for k,v in vals.items()}; coverage=[]
    for g in (1,2,3):
        for game in DOMAINS:
            for lv in range(1,11):
                k=(g,game,lv); v=cells[k]; coverage.append(dict(grade=g,game=game,level=lv,children=len(set(x[0] for x in v)),sessions=len(v),forms=dict(Counter(x[1] for x in v)),form_stats=form_stats(v),norms={name:n for (key,name),n in norms.items() if key==k}))
    candidates=[]; evaluated=defaultdict(list)
    for part,child,r,m in rows:
        d=r['metadata']; k=(d['grade'],d['game_id'],d['level']); name=m['primary_name']; z=zscore(m['primary_value'],norms.get((k,name),{}),name); p=timelines[part,child,d['game_id']][d['session_no_game']]['level_reached']; pz=zscore(p,norm(prog[d['game_id'],d['session_no_game']]),'progress'); checked,reason=motor_checked({name:m['primary_value']},d.get('motor_baseline_ms'),motor[d['grade']]); z=zscore(checked[name],norms.get((k,name),{}),name); combined=min(z,pz) if z is not None and pz is not None else None
        evaluated[child].append(dict(game_id=d['game_id'],date=r['korean_date'],session_no_game=d['session_no_game'],z=combined,status=d['status'],level=d['level'],level_z=z,progress_z=pz,label=label(combined),hold_reason=(reason if checked[name] is None and reason else "insufficient_comparison" if combined is None else None)))
        if d['level']==1 and d['session_no_game']==1: candidates.append(dict(part=part,child_id=child,grade=d['grade'],game=d['game_id'],level=1,values=features(r,m),denominators={k:v['denominator'] for k,v in m.items() if isinstance(v,dict) and 'denominator' in v},repeated_errors=None))
    schemas={}; groups=defaultdict(list)
    for row in candidates: groups[row['grade'],row['game']].append(row)
    for k,v in groups.items():
        train=[r['values'] for r in v if r['part']=='train']; schemas[str(k)]=schema20(train)
    report=dict(norm_version=VERSION,norm_status='provisional',source='check10 train only',seed=2026,pass_acc=C['pass_acc'],date=datetime.now(timezone.utc).isoformat(),coverage=coverage,additional18=coverage18(rows),inclusion='eligible train; child mean; completed progress',formula='(x-m)/(1.4826*MAD)',progress_norms={str(k):norm(v) for k,v in prog.items()},empty=sum(not x['children'] for x in coverage),eligible_rows=len(rows),split_overlap=0,test_opened=False,candidates=candidates,schemas=schemas,rule_results={child:{'domains':{domain:domain19(v,[g for g,d in DOMAINS.items() if d==domain]) for domain in set(DOMAINS.values())},'child_id':child,'evaluated_at':datetime.now(timezone.utc).isoformat(),'norm_version':VERSION,'norm_status':'provisional','quality_flags':[],'secondary':{},'overall_level':'hold','hold_reasons':['insufficient_norm']} for child,v in evaluated.items()},model_training=False)
    report['rule_results']={child:result_json(child,v,{},VERSION,report['date']) for child,v in evaluated.items()}
    report['model_tables']=tables(rows)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8'); print(json.dumps({k:report[k] for k in ('empty','eligible_rows','split_overlap','test_opened','model_training')})); print('candidate rows',len(candidates))
if __name__=='__main__':run()
