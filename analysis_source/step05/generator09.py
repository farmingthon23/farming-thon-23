"""09: 합성 세션 전용. 실제 문항 은행이 없는 설정은 개발용으로 표시한다."""
import argparse,json,random,uuid
from pathlib import Path
from collections import defaultdict,Counter
from datetime import datetime,timedelta,timezone
from statistics import median
from .session_reader import DOMAINS,read
from .quality07 import C
from .metrics08 import analyze_sessions
from .distribution_check import split
ROOT=Path(__file__).parent
P=json.loads((ROOT/'personas.json').read_text(encoding="utf-8"))['personas']
CFG=json.loads((ROOT/'generator09_config.json').read_text(encoding="utf-8"))
G=list(DOMAINS)

def generate(seed, copies=1, schedule=None, single=False, force=None, start_level=1, boundary=None):
    # 개인, 일별 변화, 문항, 반응, 식별자 난수를 분리한다.
    personal, daily, items, response, ids, forms=[random.Random(seed*31+i) for i in range(6)]
    def uid(): return str(uuid.UUID(int=ids.getrandbits(128)))
    schedule=schedule or [G[i:i+2] for i in range(0,10,2)]*2
    people=[]; sessions=[]
    for p in (P[:1] if single else P):
      for _ in range(copies):
        child=uid(); people.append({'child_id':child,'persona_code':p['code']}); base=personal.uniform(*p['first_correct_probability']); speed=personal.uniform(*p['reaction_center_ms']); hp=personal.uniform(*p['hint_probability']); rp=personal.uniform(*p['retry_probability']); states={}; overall=0
        for day,games in enumerate(schedule):
          shift=daily.uniform(*p['daily_probability_shift']); mult=daily.uniform(*p['daily_time_multiplier'])
          for slot,g in enumerate(games):
            overall+=1; level,prev,num=states.get(g,(start_level,None,0)); form=forms.choice([f for f in 'ABC' if f!=prev]); n=C['expected'][g][form][str(level)]; trials=[]; clock=0
            red=set(items.sample(range(n),CFG['red_count'][str(level)])) if g=='go_nogo' else set(); switches=set(items.sample(range(1,n),CFG['switch_count'][str(level)])) if g=='rule_shift' else set(); same=set(items.sample(range(n),5)) if g=='sound_same' else set(); rule=0
            for q in range(n if boundary not in ('abandoned','early','partial') else 3):
              extra={}; load=None; unit=None; target=items.randrange(4); wrong=(target+1)%4; tag='wrong_choice'; enabled=clock+300
              if g in ('seq_tap','digit_back'):
                load=CFG['memory_load'][g].get(str(level)); unit='cells' if g=='seq_tap' else 'digits'; seq=items.sample(range(1,10),load or 2); target=seq if g=='seq_tap' else seq[::-1]; wrong=target[::-1]; extra={'target_seq':seq,'direction':'forward' if g=='seq_tap' else 'backward'}; tag='swap'; enabled=clock+500*len(seq)
              elif g=='go_nogo': target=q not in red; wrong=not target; extra={'signal':'go' if target else 'nogo'}; tag='omission' if target else 'commission'
              elif g=='sound_same': target=0 if q in same else 1; wrong=1-target; extra={'is_same':q in same}
              elif g=='rule_shift':
                prev_rule=rule if q else None; rule=1-rule if q in switches else rule; target=rule; wrong=1-rule; extra={'prev_rule':prev_rule,'is_switch':q in switches,'rule':rule}; tag='perseverative' if q in switches else 'wrong_choice'
              elif g=='num_sense': extra={'item_type':'compare' if q<6 else 'equation','question':'more' if q<3 else 'less' if q<6 else 'equation'}
              probability=max(.05,min(.98,base+shift-.025*(level-1))); ok=response.random()<probability if force is None else force(g,day,q); submitted=target if ok else wrong; correct=submitted==target
              rt=max(150,round(response.gauss(speed*mult,250))); rt=None if g=='go_nogo' and not submitted else min(rt,CFG['go_window_ms'][str(level)]) if g=='go_nogo' else min(rt,25000) if g=='sign_search' else rt
              if g=='sign_search': extra.update(hits=int(correct),targets=1,false_alarms=int(not correct))
              if g=='sound_same': extra['first_choice_idx']=submitted
              if g=='pic_match': extra['chosen_transform']='identity' if correct else items.choice(['rotation','reflection']); tag=extra['chosen_transform']
              if g in ('seq_tap','digit_back'): extra['input_seq']=submitted
              # 허용 여부 미확인 게임에는 도움을 생성하지 않는다.
              hint=int(not correct and g in CFG['hint_games'] and response.random()<hp); retry=int(not correct and g in CFG['retry_games'] and response.random()<rp); final=target if retry and response.random()<.6 else submitted; after=max(150,round(speed*mult)) if retry else None
              result='correct_first' if correct else 'correct_after_hint' if hint and final==target else 'correct_after_retry' if retry and final==target else 'timeout' if g=='go_nogo' and target and not submitted else 'wrong'
              extra.update(synthetic_target=target,synthetic_submission=submitted,synthetic_retry_submission=final if retry else None,synthetic_hint_ms=400 if hint else None)
              trials.append(dict(trial_no=q+1,item_id=f'{g}-{form}-{level}-{q+1}',is_practice=False,level=level,load=load,load_unit=unit,presented_at_ms=clock,input_enabled_at_ms=enabled,rt_ms=rt,is_correct_first=correct,result=result,wrong_count=int(not correct)+int(retry and final!=target),hint_count=hint,hint_level_max=hint,retry_count=retry,rt_after_help_ms=after,error_type=[] if correct else [tag],extra=extra)); clock=enabled+(rt or (CFG['go_window_ms'][str(level)] if g=='go_nogo' else 0))+400*hint+(after or 0)+100
            finished=len(trials)==n; acc=sum(t['is_correct_first'] for t in trials)/n; passed=finished and not any(t['hint_count'] for t in trials) and round(acc,3)>=C['pass_acc']; nxt=min(10,level+1) if passed else level; states[g]=(nxt,form,num+1)
            sessions.append(dict(schema_version='0.2.0',synthetic=True,session_id=uid(),child_id=child,grade=p['grade'],game_id=g,domain=DOMAINS[g],started_at=(datetime(2026,12,19,9+slot,tzinfo=timezone(timedelta(hours=9)))+timedelta(days=day)).isoformat(),duration_ms=clock,level=level,form_id=form,session_no_overall=overall,session_no_game=num+1,status='abandoned' if boundary=='abandoned' else 'completed',stopped_early=boundary=='early',device={'os':'synthetic'},app_version='synthetic09',motor_baseline_ms=None,summary={},level_result=dict(passed=passed,finished=finished,expected_trials=n,played_trials=len(trials),next_level=nxt,first_try_acc=acc),trials=trials))
    return sessions,people

def save(path,data): path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
def verify(rows):
    by=defaultdict(list); dates=defaultdict(list)
    for s in rows:
      by[s['child_id'],s['game_id']].append(s); dates[s['child_id'],s['started_at'][:10]].append(s)
      assert all(t['is_correct_first']==(t['extra']['synthetic_target']==t['extra']['synthetic_submission']) for t in s['trials'])
    for ss in by.values():
      assert [s['session_no_game'] for s in ss]==list(range(1,len(ss)+1))
      for a,b in zip(ss,ss[1:]): assert a['form_id']!=b['form_id'] and a['level_result']['next_level']==b['level']
    assert len({s['session_id'] for s in rows})==len(rows)
    return {'children':len({s['child_id'] for s in rows}),'sessions':len(rows),'trials':sum(len(s['trials']) for s in rows),'games':dict(Counter(s['game_id'] for s in rows)),'daily_pairing':all(len(ss)==2 and ss[0]['domain']==ss[1]['domain'] for ss in dates.values())}

def run(out,seed):
    out=Path(out); out.mkdir(parents=True,exist_ok=False); report={}
    for name,copies,schedule,single in [('single',1,[[G[0]]],True),('nine',1,[G[:2]]*2,False),('distribution',10,None,False)]:
      rows,people=generate(seed+copies+(1 if single else 0),copies,schedule,single); path=out/(name+'.json'); save(path,rows); data=read(path); assert data['valid_sessions']==len(rows); result=analyze_sessions(data); assert not any(r['quality']['pass_mismatch'] for r in result['sessions']); report[name]=verify(rows); report[name]['quality']=dict(Counter(r['quality']['quality'] for r in result['sessions'])); groups=defaultdict(list); codes={p['child_id']:p['persona_code'] for p in people}
      for r in result['sessions']:
        q=r['quality']; groups[codes[q['child_id']],q['game_id'],q['level']].append(r)
      save(out/(name+'_metrics.json'),[{'persona':k[0],'game':k[1],'level':k[2],'sessions':v} for k,v in groups.items()]); save(out/(name+'_people.json'),people)
    rows,people=generate(seed+999,10); parts=split(people,seed); assert [len(v) for v in parts.values()]==[63,13,14]; assert len(set().union(*map(set,parts.values())))==90; save(out/'split_manifest.json',parts)
    for k,v in parts.items(): save(out/(k+'.json'),[s for s in rows if s['child_id'] in set(v)])
    report['split']={k:len(v) for k,v in parts.items()}; report['split_test_scores']='not analyzed'; report['next_schedule']=[G[i:i+2] for i in range(0,10,2)]*2
    for name,affected in [('no_signal',[]),('one_domain',['working_memory']),('multiple_domains',['working_memory','attention'])]:
      r,_=generate(seed+123,1,single=True,force=lambda g,d,q: DOMAINS[g] not in affected or q>=5); save(out/(name+'.json'),r)
    for name,g,level,boundary in [('upper','rule_shift',10,None),('early','seq_tap',1,'early'),('abandoned','seq_tap',1,'abandoned'),('partial','seq_tap',1,'partial')]:
      r,_=generate(seed+77,1,[[g]],True,start_level=level,boundary=boundary); path=out/(name+'.json'); save(path,r); report[name]=analyze_sessions(read(path))['sessions'][0]['quality']['quality']
    save(out/'report.json',report); return report
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--output',required=True); p.add_argument('--seed',type=int,default=2026); a=p.parse_args(); print(json.dumps(run(a.output,a.seed),ensure_ascii=False,indent=2))
