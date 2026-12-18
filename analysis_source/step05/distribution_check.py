"""04번: 합성 분포 점검과 아동 단위 분할. 표준 라이브러리만 사용."""
import argparse, json, random, hashlib
from pathlib import Path
from collections import defaultdict, Counter
from statistics import median
from .synthetic_generator import generate, contrasts
from .preprocessor import preprocess
from .statistics_analyzer import analyze
from .feature_extractor import extract

def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf8')

def cohort(n, seed):
    # 기존 생성기를 독립 시드로 반복 호출해 조합별 동일 인원을 확보한다.
    events=[]; people=[]; keys={}
    for i in range(n):
        r,e=generate(seed+i*1009, grade_tasks=True)
        events.extend(r); people.extend(e['people']); keys.update(e['answer_key'])
    return events,people,keys

def split(people, seed):
    # 학년별로 유형을 섞되 한 아동의 모든 판은 동일 집합에 둔다.
    rng=random.Random(seed); out={k:[] for k in ('train','calibration','test')}
    by=defaultdict(list)
    for p in people: by[p['persona_code']].append(p['child_id'])
    for j,(code,ids) in enumerate(sorted(by.items())):
        rng.shuffle(ids); n=len(ids); a=round(n*.7); b=(n-a)//2
        if (n-a)%2 and j%2==0: b+=1
        # 90명은 63/13/14, 600명은 학년별 140/30/30으로 별도 계획.
        if n==10: b=2 if j<4 else 1
        for k,v in zip(out,(ids[:a],ids[a:a+b],ids[a+b:])): out[k].extend(v)
    return out

def metrics(rows,people):
    by=defaultdict(list)
    for r in rows: by[r['child_id']].append(r)
    groups=defaultdict(list)
    for p in people:
        r=by[p['child_id']]; report=analyze(preprocess(r)); s=report['groups'][0]
        q=defaultdict(list)
        for x in r: q[x['session_id'],x['question_id']].append(x)
        eligible=improved=0
        for v in q.values():
            v=sorted(v,key=lambda x:x['order']); a=[x for x in v if x['kind']=='answer']; h=[x for x in v if x['kind']=='hint']
            if a and h and not a[0]['correct'] and len(a)>1 and a[-1]['order']>h[0]['order']:
                eligible+=1; improved+=a[-1]['correct']
        groups[p['persona_code']].append(dict(child_id=p['child_id'],wrong=s['first_wrong_rate']['fraction'],hint=s['hint_rate']['fraction'],retry=s['retry_rate']['fraction'],median_ms=s['median_ms'],sd_ms=s['population_sd_ms'],hint_improvement=improved/eligible if eligible else None,hint_eligible=eligible,error_sessions=sum(s['error_session_counts'].values()),missing=s['no_first_answer']+s['missing_first_time'],missing_rate=(s['no_first_answer']+s['missing_first_time'])/s['question_count'],missing_reasons={'no_first_answer':s['no_first_answer'],'missing_first_time':s['missing_first_time']},questions=s['question_count'],excluded=report['excluded']))
    summary={}
    for k,v in sorted(groups.items()):
        summary[k]={'n':len(v),'condition':'DEMO/A/demo/demo-v1','metrics':{}}
        for f in ('wrong','hint','retry','median_ms','sd_ms','hint_improvement','error_sessions','missing','missing_rate'):
            a=[x[f] for x in v if x[f] is not None]; summary[k]['metrics'][f]={'min':min(a) if a else None,'median':median(a) if a else None,'max':max(a) if a else None,'n':len(a)}
    return summary,groups

def grade_control():
    # 같은 시드와 동일 페르소나 설정에서 학년만 변경한다.
    results=[]
    for g in (1,2,3):
        r,e=generate(2026,single=True,grade_override=g,grade_tasks=True)
        results.append({'grade':g,'lengths':[len(v) for v in e['answer_key'].values()], 'settings':e['people'][0]['settings']})
    return {'runs':results,'passed':len({tuple(x['lengths']) for x in results})==3 and all(x['settings']==results[0]['settings'] for x in results)}

def repeat_control():
    # 동일 오답률이지만 오류 발생 판 수가 다른 명시적 대조 사례.
    out=[]
    for case in ('concentrated','repeated'):
        rows=[]
        for day in range(2):
            for q in range(10):
                wrong=q< (8 if day==0 else 0) if case=='concentrated' else q<4
                base=dict(child_id='control',grade='2',game_id='DEMO',game_type='A',variant_id='A',difficulty='demo',measurement='demo-v1',session_id=f's{day}',question_id=f'Q{q}',practice=False,status='completed')
                for j,(kind,extra) in enumerate([('shown',{}),('answer',{'correct':not wrong,'reaction_ms':1000})]+([('error',{'error_type':'sequence_confusion'})] if wrong else [])):
                    rows.append(dict(base,event_id=f'{day}-{q}-{j}',order=q*3+j+1,kind=kind,**extra))
        a=analyze(preprocess(rows))['groups'][0]
        out.append({'case':case,'configured_wrong':8,'observed_wrong':a['first_wrong_rate'],'error_sessions':a['error_session_counts'],'repeated_error_types':a['repeated_error_types']})
    return out

def plan600():
    # 실행하지 않고 학년별 정확한 인원 배분만 계산한다.
    counts={f'{g}{t}':66 if (g,t) in [(1,'C'),(2,'B'),(3,'A')] else 67 for g in (1,2,3) for t in 'ABC'}
    return {'types':counts,'children':sum(counts.values()),'train':420,'calibration':90,'test':90,'sessions':1200,'questions':12000}

def run(folder,seed=2026):
    folder=Path(folder); folder.mkdir(parents=True,exist_ok=False)
    # 평가 정의를 데이터 생성 전에 고정한다. 설정과 관찰 결과는 별개다.
    save(folder/'evaluation_definition.json',{'repeat':'동일 오류가 서로 다른 2판 이상에서 관찰됨','contrast':['slow_accurate','fast_inaccurate'],'seed':seed,'labels':'합성 설정이며 임상 정답 아님'})
    # 분포 점검 자료와 분할 자료를 독립 시드로 생성한다.
    rows,people,keys=cohort(10,seed); summary,detail=metrics(rows,people)
    save(folder/'distribution.json',summary); save(folder/'distribution_people.json',detail)
    d=folder/'distribution_raw'; d.mkdir(); save(d/'events.json',rows); save(d/'evaluation.json',{'people':people,'answer_key':keys})
    c,k=contrasts(); save(d/'contrast_events.json',c); save(d/'contrast_evaluation.json',k)
    # 동일 시드에서 학년별 문제 정답열 비교: 현재 생성기는 공통 문제를 사용한다.
    first=people[:9]; signatures={p['persona_code']:[keys[f"{p['days'][0]['session_id']}/Q{i}"] for i in range(1,11)] for p in first}
    checks={'grade_problem_difference':grade_control()['passed'],'hint_retry_always_equal':all(x['hint']==x['retry'] for v in detail.values() for x in v),'answer_consistency':all(r['correct']==(r['submitted']==keys[f"{r['session_id']}/{r['question_id']}"]) for r in rows if r['kind']=='answer'),'missing_questions':sum(x['missing'] for v in detail.values() for x in v),'id_format_ok':all(len(p['child_id'])==32 and all(c in '0123456789abcdef' for c in p['child_id']) for p in people)}
    save(folder/'checks.json',checks)
    save(folder/'grade_control.json',grade_control())
    save(folder/'repeat_control.json',repeat_control())
    rows,people,keys=cohort(10,seed+1000000); sets=split(people,seed); save(folder/'split_manifest.json',sets)
    assert len(set().union(*map(set,sets.values())))==sum(map(len,sets.values()))==90
    integrity={}
    for name,ids in sets.items():
        dest=folder/name; dest.mkdir(); ids=set(ids); rr=[r for r in rows if r['child_id'] in ids]; pp=[p for p in people if p['child_id'] in ids]; ss={r['session_id'] for r in rr}; kk={k:v for k,v in keys.items() if k.split('/')[0] in ss}
        save(dest/'events.json',rr); save(dest/'evaluation.json',{'people':pp,'answer_key':kk})
        integrity[name]={'children':len(ids),'sessions':len(ss),'questions':len(kk),'events':len(rr),'types':dict(Counter(p['persona_code'] for p in pp)),'sha256':{f:hashlib.sha256((dest/f).read_bytes()).hexdigest() for f in ('events.json','evaluation.json')}}
        if name!='test':
            report=analyze(preprocess(rr)); report['feature_candidates']=extract(report); save(dest/'analysis.json',report)
    save(folder/'integrity.json',integrity)
    return {k:{a:v[a] for a in ('children','sessions','questions','events')} for k,v in integrity.items()},checks

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--output'); p.add_argument('--plan600',action='store_true'); p.add_argument('--seed',type=int,default=2026); a=p.parse_args(); print(json.dumps(plan600() if a.plan600 else run(a.output,a.seed),ensure_ascii=False,indent=2))
