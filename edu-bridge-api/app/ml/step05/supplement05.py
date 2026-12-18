"""18~20 보완 함수. 개발용 자료만 사용한다."""
from collections import defaultdict, Counter
from statistics import median, mean
from .analysis05 import norm, label, overall
import math

def coverage18(rows):
    groups=defaultdict(list); motor=defaultdict(lambda:defaultdict(list))
    for part,child,r,m in rows:
        if part!='train': continue
        d=r['metadata']; lv=d['level']; band='1-3' if lv<=3 else '4-7' if lv<=7 else '8-10'
        groups[d['grade'],d['game_id'],band].append(child)
        b=d.get('motor_baseline_ms')
        if isinstance(b,(int,float)) and b>0: motor[d['grade']][child].append(b)
    from .session_reader import DOMAINS
    return {'bands':[dict(grade=g,game=k,band=b,children=len(set(groups[g,k,b])),sessions=len(groups[g,k,b])) for g in (1,2,3) for k in DOMAINS for b in ('1-3','4-7','8-10')], 'motor_norms':{g:norm(motor[g]) for g in (1,2,3)}}

def motor_flag(value,n):
    if value is None or n['status']!='provisional': return None
    return value>n['median']+2*1.4826*n['mad']

def form_stats(rows):
    groups=defaultdict(lambda:defaultdict(list))
    for child,form,value in rows:
        if value is not None: groups[form][child].append(value)
    return {f:dict(children=len(groups[f]),sessions=sum(map(len,groups[f].values())),median=median([mean(v) for v in groups[f].values()]) if groups[f] else None,distinct=len(set(x for v in groups[f].values() for x in v))) for f in 'ABC'}

def parent_score(answers):
    if not isinstance(answers,list) or not 3<=len(answers)<=5 or any(type(a) is not bool for a in answers): return None,None
    s=sum(answers)/len(answers); return s,s>=.5

def domain19(rows,games,answers=None):
    from .analysis05 import domain_result
    valid=[r for r in rows if r.get('status')=='completed' and r.get('z') is not None]
    result=domain_result(valid,games); s,p=parent_score(answers)
    result.update(parent_score=s,parent_match=p,game_levels={g:{str(r['session_no_game']):{'level':r.get('level'),'label':label(r.get('z')),'level_z':r.get('level_z'),'progress_z':r.get('progress_z')} for r in rows if r['game_id']==g} for g in games},progress={g:{str(r['session_no_game']):r.get('progress_z') for r in rows if r['game_id']==g} for g in games})
    return result

def repeated_errors(metrics):
    if len(metrics)<2:return None
    counts=Counter(k for m in metrics for k,v in m.get('error_session_counts',{}).items() if v)
    return sum(max(v-1,0) for v in counts.values())

def schema20(train):
    # 훈련 자료만으로 상수, 결측, 선형 종속 열을 제거한다.
    keys=sorted(set().union(*(set(r) for r in train))); keep=[]; basis=[]; excluded={}
    for k in keys:
        v=[r.get(k) for r in train]
        if not v or any(type(x) not in (int,float) or not math.isfinite(x) for x in v): excluded[k]='missing'; continue
        a=[x-mean(v) for x in v]; size=math.sqrt(sum(x*x for x in a))
        if size==0: excluded[k]='constant'; continue
        a=[x/size for x in a]
        for b in basis:
            dot=sum(x*y for x,y in zip(a,b)); a=[x-dot*y for x,y in zip(a,b)]
        size=math.sqrt(sum(x*x for x in a))
        if size<1e-9: excluded[k]='linear_dependency'; continue
        basis.append([x/size for x in a]); keep.append(k)
    return {'columns':keep,'excluded':excluded,'train_rows':len(train),'status':'insufficient' if len(train)<30 else 'provisional'}
