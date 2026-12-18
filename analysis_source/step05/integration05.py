"""05 통합 보완: 개발용 익명 자료 전용."""
import math
from collections import defaultdict
from .supplement05 import motor_flag, domain19, repeated_errors, schema20
from .analysis05 import overall, features
from .session_reader import DOMAINS

TIME={'rt_rel','rt_median_ms','rt_std_ms','switch_cost_ms'}
def motor_checked(values, baseline, reference):
    # 기준 부족과 운동 기준 초과를 구분하고 시간 지표만 보류한다.
    flag=motor_flag(baseline,reference)
    reason='motor_above_reference' if flag else 'motor_reference_unavailable' if flag is None else None
    return {k:None if reason and k in TIME else v for k,v in values.items()},reason

def result_json(child, rows, answers, version, timestamp):
    domains={}
    for d in sorted(set(DOMAINS.values())):
        games=[g for g,v in DOMAINS.items() if v==d]
        domains[d]=dict(domain=d,**domain19(rows,games,answers.get(d)))
    level=overall(list(domains.values()))
    reasons=[f'{d}:insufficient_data' for d,v in domains.items() if v['insufficient_data']]
    if level=='hold' and not reasons: reasons.append('parent_match_unresolved')
    return dict(child_id=child,evaluated_at=timestamp,norm_version=version,norm_status='provisional',domains=domains,overall_level=level,hold_reasons=reasons,quality_flags=sorted({r['hold_reason'] for r in rows if r.get('hold_reason')}),secondary={})

def tables(rows):
    # 동일 아동/학년/게임/단계/측정 방식/문항 수의 첫 두 판만 선택.
    groups=defaultdict(list)
    for part,child,r,m in rows:
        d=r['metadata']; t=[x for x in r['trials'] if not x['is_practice']]
        if d['status']!='completed' or d['level']!=1: continue
        key=(part,child,d['grade'],d['game_id'],d['level'],str(d.get('app_version')),len(t))
        groups[key].append((r,m))
    models=defaultdict(list)
    for key,records in groups.items():
        part,child,grade,game,level,version,count=key
        records.sort(key=lambda x:x[0]['metadata']['session_no_game'])
        if records[0][0]['metadata']['session_no_game']!=1: continue
        for n in (1,2):
            if len(records)<n: continue
            chosen=records[:n]
            if [r['metadata']['session_no_game'] for r,m in chosen]!=list(range(1,n+1)): continue
            fs=[features(r,m) for r,m in chosen]; values={k:sum(f[k] for f in fs)/n if all(f.get(k) is not None for f in fs) else None for k in fs[0]}
            if n==2: values['repeated_errors']=repeated_errors([m for r,m in chosen])
            models[(grade,game,level,version,count,n)].append(dict(part=part,child_id=child,values=values,denominators=[{k:v['denominator'] for k,v in m.items() if isinstance(v,dict) and 'denominator' in v} for r,m in chosen]))
    output=[]
    for key,rs in sorted(models.items(),key=lambda x:str(x[0])):
        train=[r['values'] for r in rs if r['part']=='train']; schema=schema20(train); cols=schema['columns']; numeric=[]; excluded=[]
        for r in rs:
            v=[r['values'].get(k) for k in cols]
            if not cols or any(type(x) not in (int,float) or not math.isfinite(x) for x in v): excluded.append(dict(child_id=r['child_id'],part=r['part'],reason='missing_or_no_columns')); continue
            numeric.append(dict(child_id=r['child_id'],part=r['part'],vector=v))
        output.append(dict(condition=list(key),schema=schema,units={k:'ms' if k.endswith('_ms') else 'count' if k=='repeated_errors' else 'ratio' for k in cols},numeric_rows=numeric,excluded=excluded,ready=bool(cols) and schema['status']=='provisional',candidates=rs))
    return output
