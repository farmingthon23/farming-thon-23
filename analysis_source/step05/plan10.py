"""10번: 계획과 문서 기반 소규모 시험. 실제 게임 미확인으로 본생성 금지."""
import argparse, json, hashlib, random
from pathlib import Path
from collections import Counter, defaultdict
from .generator09 import generate, verify, save, G, P, ROOT
from .distribution_check import split
from .session_reader import read
from .metrics08 import analyze_sessions
from .quality07 import C

def roster(seed):
    # 학년마다 66명인 유형을 순환하고, 학년별 분할을 정확히 고정한다.
    people=[]; parts={k:[] for k in ('train','calibration','test')}; rng=random.Random(seed)
    for grade in range(1,4):
        group=[]
        for j,b in enumerate('ABC'):
            group.extend(dict(child_id=f'plan-{grade}{b}-{i:03}',grade=grade,persona_code=f'{grade}{b}') for i in range(66 if j==grade-1 else 67))
        people.extend(group); rng.shuffle(group)
        for k,rows in zip(parts,(group[:140],group[140:170],group[170:])): parts[k].extend(x['child_id'] for x in rows)
    return people,parts

def counts(people,parts):
    lookup={p['child_id']:p['grade'] for p in people}; return {k:dict(Counter(lookup[i] for i in v)) for k,v in parts.items()}

def plan(seed):
    people,parts=roster(seed); schedule=[G[i:i+2] for i in range(0,10,2)]*2
    return dict(version='10.0',seed=seed,status='document_only_full_generation_blocked',schedule=schedule,children=600,planned_sessions=12000,planned_trials_range=[123600,126000],persona_counts=dict(Counter(p['persona_code'] for p in people)),split_counts={k:len(v) for k,v in parts.items()},grade_split=counts(people,parts),legacy_grade_split=counts(people,split(people,seed)),expected_trials=C['expected'],early_stop='not planned; actual counts separate',evaluation='No model fitting or test scoring; synthetic development only',config_hashes={f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in ('generator09_config.json','quality_config.json','personas.json','generator09.py')})

def run(out,seed):
    out=Path(out); out.mkdir(parents=True,exist_ok=False); p=plan(seed); save(out/'plan.json',p); people,parts=roster(seed); save(out/'planned_roster.json',people); save(out/'planned_split.json',parts)
    # 9명은 본생성 자료와 분리된 기능 시험이다. 시험 집합은 계산하지 않는다.
    rows,small=generate(seed,1,p['schedule']); lookup={s['child_id']:s['grade'] for s in rows}; smallparts={k:[x['child_id'] for x in small if x['persona_code'].endswith(b)] for k,b in zip(('train','calibration','test'),'ABC')}; ids=set(); report={}; observed=defaultdict(set)
    for k,group in smallparts.items():
        assert not ids.intersection(group); ids.update(group); subset=[s for s in rows if s['child_id'] in group]; folder=out/k; folder.mkdir(); quality=Counter(); trials=0
        for child in group:
            data=[s for s in subset if s['child_id']==child]; path=folder/(child+'.json'); save(path,data); trials+=sum(len(s['trials']) for s in data)
            if k!='test':
                parsed=read(path); assert parsed['valid_sessions']==len(data); result=analyze_sessions(parsed); quality.update(r['quality']['quality'] for r in result['sessions']); save(folder/(child+'.metrics.json'),result)
                for s in data: observed[s['grade'],s['game_id'],s['level']].add(child)
            else: assert json.loads(path.read_text(encoding='utf8'))==data
        report[k]={'children':len(group),'sessions':len(subset),'trials':trials,'quality':dict(quality) if k!='test' else 'not analyzed','events':None}
    assert len(ids)==9
    coverage=[dict(grade=g,game=game,level=l,children=len(observed[g,game,l])) for g in (1,2,3) for game in G for l in range(1,11)]
    save(out/'coverage.json',coverage); save(out/'small_split.json',smallparts)
    result={'small':report,'total':{'children':9,'sessions':len(rows),'trials':sum(len(s['trials']) for s in rows)},'overlap':0,'coverage_empty':sum(x['children']==0 for x in coverage),'coverage_scope':'train/calibration only','full_generation':'blocked: actual game session unavailable','events':'trial schema has no independent event stream'}
    save(out/'report.json',result); save(out/'hashes.json',{str(f.relative_to(out)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(out.rglob('*.json'))}); return result

if __name__=='__main__':
    a=argparse.ArgumentParser(); a.add_argument('--plan',action='store_true'); a.add_argument('--output'); a.add_argument('--seed',type=int,default=2026); args=a.parse_args(); print(json.dumps(plan(args.seed) if args.plan else run(args.output,args.seed),ensure_ascii=False,indent=2))
