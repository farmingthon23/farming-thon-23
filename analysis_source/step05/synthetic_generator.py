"""03번: 익명 합성 기록만 생성하는 소규모 시험기."""
import argparse, json, random
from pathlib import Path
from .persona_config import read_config, validate, for_game, BOUNDS
from .preprocessor import preprocess
from .statistics_analyzer import analyze
from .feature_extractor import extract
from .data_loader import load


def generate(seed=2026, single=False, grade_override=None, grade_tasks=False):
    ps=read_config('personas.json')['personas']; gs=read_config('games_test.json')['games']
    validate(ps,gs)
    game=next(g for g in gs if g['game_id']=='DEMO' and g['variant_id']=='A')
    # 문제 난수, 답안 난수, 익명 ID 난수를 분리한다.
    problems=random.Random(seed+1); rng=random.Random(seed+2); ids=random.Random(seed+3)
    def uid(): return f'{ids.getrandbits(128):032x}'
    selected=ps[:1] if single else list(ps)
    ids.shuffle(selected)
    sets={ (day,q):problems.sample(list(range(1,7)),3+(q>=5)) for day in range(2) for q in range(10)}
    raw=[]; evaluation=[]; keys={}
    for p in selected:
        p=for_game(p,game); child=uid()
        # 개발용 학년별 기억 부하: 실제 교육과정 기준은 아님.
        grade=grade_override or p["grade"]
        base={k:rng.uniform(*p[k]) for k in BOUNDS if not k.startswith('daily_')}
        entry={'child_id':child,'persona_code':p['code'],'settings':base,'days':[]}; evaluation.append(entry)
        for day in range(1 if single else 2):
            shift=rng.uniform(*p['daily_probability_shift']); mult=rng.uniform(*p['daily_time_multiplier'])
            sid=uid(); entry['days'].append({'session_id':sid,'day':day,'shift':shift,'multiplier':mult})
            order=0; clock=0
            for q in range(10):
                target=sets[day,q]
                if grade_tasks:
                    target=random.Random(seed+1+day*100+q).sample(list(range(1,10)), grade+2+(q>=5))
                qid=f'Q{q+1}'; keys[f'{sid}/{qid}']=target
                meta=dict(child_id=child,grade=str(grade),game_id=game['game_id'],game_type=game['variant_id'],variant_id=game['variant_id'],difficulty='demo',measurement='demo-v1',session_id=sid,question_id=qid,practice=False,status='completed',day_index=day)
                def emit(kind, **extra):
                    nonlocal order
                    order+=1; raw.append(dict(meta,event_id=uid(),order=order,elapsed_ms=clock,kind=kind,**extra))
                def answer(ok):
                    nonlocal clock
                    submitted=list(target)
                    if not ok: submitted[0],submitted[1]=submitted[1],submitted[0]
                    t=max(0,round(rng.gauss(base['reaction_center_ms']*mult,base['reaction_spread_ms'])))
                    clock+=t; correct=submitted==target
                    emit('answer',correct=correct,reaction_ms=t,submitted=submitted)
                    if not correct: emit('error',error_type='sequence_confusion')
                    return correct
                emit('shown')
                prob=base['first_correct_probability']+shift-base['step_load_penalty']*(q/9)-base['memory_load_penalty']*(len(target)-3)-base['target_task_penalty']*(q>=5)
                ok=rng.random()<max(0,min(1,prob))
                if q>=5 and rng.random()<base['target_error_repeat_probability']: ok=False
                if not answer(ok):
                    hint=game['hint_allowed'] and rng.random()<base['hint_probability']
                    if hint: emit('hint')
                    if game['retry_allowed'] and rng.random()<base['retry_probability']:
                        answer(rng.random()<(base['hint_improvement_probability'] if hint else max(0,min(1,prob))))
    # 원본에는 유형, 설정, 정답표를 넣지 않는다.
    return raw,{'seed':seed,'status':'synthetic_test_only','people':evaluation,'answer_key':keys,'grade_effect':'synthetic_memory_load' if grade_tasks else 'not_implemented'}


def contrasts():
    # 확률과 별도로 명시적인 대조 사례를 검증한다.
    rows=[]; keys={}
    for case in range(2):
        sid=f'contrast-{case}'; order=0; clock=0
        for q in range(10):
            target=[1,2,3]; qid=f'Q{q+1}'; keys[f'{sid}/{qid}']=target
            def emit(kind,**extra):
                nonlocal order
                order+=1; rows.append(dict(event_id=f'{sid}-{order}',order=order,child_id=f'contrast-child-{case}',grade='2',game_id='DEMO',game_type='A',variant_id='A',difficulty='demo',measurement='demo-v1',session_id=sid,question_id=qid,practice=False,status='completed',kind=kind,elapsed_ms=clock,**extra))
            emit('shown'); ok=case==0 or q<2; t=5000 if case==0 else 300; clock+=t
            emit('answer',correct=ok,reaction_ms=t,submitted=target if ok else [2,1,3])
            if not ok:
                emit('error',error_type='sequence_confusion')
                if q in (2,3):
                    if q==3: emit('hint')
                    clock+=t; emit('answer',correct=True,reaction_ms=t,submitted=target)
    return rows,keys


def write_run(folder,seed,single=False):
    folder=Path(folder); folder.mkdir(parents=True,exist_ok=False)
    raw,evaldata=generate(seed,single)
    def save(name,data): (folder/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    save('events.json',raw); save('evaluation.json',evaldata)
    prepared=preprocess(load(folder/'events.json')); report=analyze(prepared); report['feature_candidates']=extract(report); save('analysis.json',report)
    summary={'children':len({r['child_id'] for r in raw}),'sessions':len(report['sessions']),'questions':sum(r['question_count'] for r in report['sessions'].values()),'events':len(raw),'answers':sum(r['answer_count'] for r in report['sessions'].values()),'excluded':report['excluded']}
    save('summary.json',summary)
    if not single:
        c,k=contrasts(); save('contrast_events.json',c); save('contrast_evaluation.json',k); save('contrast_analysis.json',analyze(preprocess(c)))
    return summary

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--seed',type=int,default=2026); p.add_argument('--single',action='store_true'); p.add_argument('--output',required=True); a=p.parse_args(); print(json.dumps(write_run(a.output,a.seed,a.single),ensure_ascii=False))
