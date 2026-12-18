"""07: 품질과 진행을 분리한다. 원본 게임 상태는 변경하지 않는다."""
import json
from pathlib import Path
from collections import defaultdict, Counter
from .session_reader import read
C=json.loads(Path(__file__).with_name('quality_config.json').read_text(encoding="utf-8"))
def ratio(n,d): return {'numerator':n,'denominator':d,'fraction':n/d if d else None}
def assess(r):
    m=r['metadata']; g=m.get('game_id'); lv=m.get('level'); lr=m.get('level_result') or {}; early=m.get('stopped_early') is True and g in ('seq_tap','digit_back')
    # 06의 불완전 완료 오류는 기억 게임 조기 종료에만 예외 적용한다.
    errors=[e for e in r['errors'] if not (early and e=='incomplete_completed_session')]
    t=list({x['trial_no']:x for x in r['trials'] if x.get('is_practice') is False}.values()); n=len(t); exp=r['expected_trials']; reasons=[]; pending=[]
    expected=C['expected'].get(g,{}).get(m.get('form_id'),{}).get(str(lv))
    if expected!=exp: pending.append('expected_mismatch')
    if errors: pending.append('input_invalid')
    if m.get('status')=='abandoned': reasons.append('abandoned')
    played=ratio(n,exp or 0)
    if not n or not exp: pending.append('no_trials')
    elif played['fraction']<C['min_played'] and not early: reasons.append('low_played')
    # 정상 빨간 신호 무입력은 시간 및 무응답 분모에서 제외한다.
    response=[x for x in t if not (g=='go_nogo' and x['extra'].get('signal')=='nogo' and x['is_correct_first'] and x.get('rt_ms') is None)]
    timed=[x for x in response if x.get('rt_ms') is not None]; fast=ratio(sum(x['rt_ms']<C['fast_ms'] for x in timed),len(timed)); timeout=ratio(sum(x.get('result') in ('timeout','skipped') for x in response),len(response))
    if fast['fraction'] is not None and fast['fraction']>C['max_fast']: reasons.append('fast')
    if timeout['fraction'] is not None and timeout['fraction']>C['max_timeout']: reasons.append('timeout')
    chosen=[x for x in t if x['extra'].get('first_choice_idx') in (0,1)] if g=='sound_same' else []
    bias=ratio(sum(x['extra']['first_choice_idx']==0 for x in chosen),len(chosen))
    if g=='sound_same':
        if not chosen: pending.append('no_choice')
        elif not C['min_same']<=bias['fraction']<=C['max_same']: reasons.append('choice_bias')
    eligible=[x for x in t if x.get('hint_level_max')!=3]; acc=ratio(sum(x['is_correct_first'] for x in eligible),len(eligible)); game_acc=ratio(sum(x['is_correct_first'] for x in t),exp or 0)
    hint=any(x['hint_count']>0 for x in t); finished=m.get('status')=='completed' and bool(exp) and n>=exp
    passed=finished and not hint and round(game_acc['fraction'],3)>=C['pass_acc']; next_level=min(10,lv+1) if passed else lv
    return {'session_id':r['session_id'],'child_id':m.get('child_id'),'game_id':g,'level':lv,'session_no_game':m.get('session_no_game'),'date':r['korean_date'],'status':m.get('status'),'stopped_early':early,'quality':'excluded' if reasons else 'pending' if pending else 'eligible','reasons':reasons,'pending':pending,'input_errors':errors,'expected_bank':expected,'played':played,'fast':fast,'timeout':timeout,'same_choice':bias,'analysis_accuracy':acc,'game_accuracy':game_acc,'hint_used':hint,'recorded_passed':lr.get('passed'),'recomputed_passed':passed,'pass_mismatch':lr.get('passed')!=passed,'next_level_draft':next_level,'coordinate_status':'available' if m.get('device') else 'pending','corrected_time_status':'available' if m.get('motor_baseline_ms') else 'pending'}
def history(rows,complete=False,include_abandoned=None,include_early=None):
    groups=defaultdict(list)
    for r in rows: groups[(r['child_id'],r['game_id'])].append(r)
    out=[]
    for (child,g),rs in groups.items():
        rs.sort(key=lambda r:r['session_no_game']); nums=[r['session_no_game'] for r in rs]; contiguous=nums==list(range(1,len(nums)+1)); policy=all((include_abandoned is not None or r['status']!='abandoned') and (include_early is not None or not r['stopped_early']) for r in rs)
        ready=complete and contiguous and policy and not any(r['input_errors'] or r['pass_mismatch'] for r in rs); counts=Counter(); clears={}; completed=0; timeline=[]
        for r in rs:
            completed+=r['status']=='completed'; lv=r['level']; included=(r['status']!='abandoned' or include_abandoned is True) and (not r['stopped_early'] or include_early is True)
            if included: counts[lv]+=1
            if included and r['recorded_passed'] is True and lv not in clears: clears[lv]=counts[lv]
            timeline.append({'session_no_game':r['session_no_game'],'completed_count':completed,'date':r['date'],'level':lv})
        out.append({'child_id':child,'game_id':g,'current_level':rs[-1]['level'],'level_reached':max((r['level'] for r in rs if r['recorded_passed'] is True),default=None),'runs_to_clear':clears if ready else None,'speed_status':'available' if ready else 'pending','timeline':timeline})
    return out
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('input'); p.add_argument('--output',default='quality_result.json'); a=p.parse_args(); data=read(a.input); rows=[assess(r) for r in data.get('sessions',[])]; result={'sessions':rows,'history':history(rows),'conflicts':data.get('conflicting_session_ids',[])}; Path(a.output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8'); print([(r['game_id'],r['quality'],r['reasons']) for r in rows])
