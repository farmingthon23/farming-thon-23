"""08: 게임별 지표. 품질 제외 판은 계산하지 않는다."""
import json, argparse
from pathlib import Path
from statistics import median, mean
from collections import Counter, defaultdict
from .session_reader import read
from .quality07 import assess, ratio

def metrics(g,t,level,baseline=None):
    # 힌트 3단계와 정답 공개 문항은 정확도에서 제외한다.
    a=[x for x in t if x.get('hint_level_max')!=3 and not x['extra'].get('excluded_from_accuracy')]
    def acc(rows): return ratio(sum(x['is_correct_first'] for x in rows),len(rows))
    def tagged(rows,tag): return ratio(sum(tag in x['error_tags_unique'] for x in rows),len(rows))
    def med(rows):
        v=[x['rt_ms'] for x in rows if x.get('rt_ms') is not None and x['rt_ms']>=150]; return median(v) if v else None
    def total_ratio(rows,n,d):
        if not rows or any(type(x['extra'].get(k)) is not int or x['extra'][k]<0 for x in rows for k in (n,d)): return None
        return ratio(sum(x['extra'][n] for x in rows),sum(x['extra'][d] for x in rows))
    h=[x for x in t if x['hint_count']>0]; rt=med(t); tags=Counter(k for x in t for k in x['error_tags_unique'])
    out={'acc_first':acc(a),'rt_median_ms':rt,'rt_rel':rt/baseline if rt is not None and type(baseline) in (int,float) and baseline>0 else None,'hint_rate':ratio(len(h),len(t)) if g!='go_nogo' else None,'help_gain':ratio(sum(x['result']=='correct_after_hint' for x in h),len(h)) if g!='go_nogo' else None,'error_type_count':len(tags),'error_trial_counts':dict(tags),'error_trials':sum(bool(x['error_tags_unique']) for x in t),'error_session_counts':{k:1 for k in tags},'loads':sorted({x['load'] for x in t if type(x.get('load')) in (int,float)}),'retry_rate':ratio(sum(x['retry_count']>0 for x in t),len(t)) if g!='go_nogo' else None}
    primary='acc_first'
    if g=='sign_search':
        primary='hit_rate'; out[primary]=total_ratio(a,'hits','targets'); out['fa_per_trial']=ratio(sum(x['extra']['false_alarms'] for x in a),len(a)) if a and all(type(x['extra'].get('false_alarms')) is int for x in a) else None
    if g=='go_nogo':
        primary='commission_rate'; red=[x for x in a if x['extra'].get('signal')=='nogo']; green=[x for x in a if x['extra'].get('signal')=='go']; out[primary]=tagged(red,'commission'); out['omission_rate']=tagged(green,'omission')
    if g in ('go_nogo','sign_search'):
        # 홀수 문항은 후반에 포함, 전체 신호 기준의 검토용 지표.
        mid=len(t)//2; f=acc([x for x in t[:mid] if x in a]); b=acc([x for x in t[mid:] if x in a]); out['late_drop']=b['fraction']-f['fraction'] if f['fraction'] is not None and b['fraction'] is not None else None; out['late_drop_policy']='draft_all_signals_odd_late'; out['late_drop_halves']=[f,b]
    if g=='rule_shift':
        primary='switch_cost_ms'; sw=[x for x in a if x['extra'].get('prev_rule') is not None and x['extra'].get('is_switch') is True]; rp=[x for x in a if x['extra'].get('prev_rule') is not None and x['extra'].get('is_switch') is False]; s,r=med(sw),med(rp); out.update(n_switch_trials=len(sw),acc_switch=acc(sw),persev_rate=tagged(a,'perseverative'),rt_switch_median_ms=s,rt_repeat_median_ms=r,initial_trials=sum(x['extra'].get('prev_rule') is None for x in a)); out[primary]=s-r if level>=4 and s is not None and r is not None else None; out['switch_cost_reason']=None if out[primary] is not None else 'level_below_4_or_missing_valid_rt'
    if g=='num_sense':
        groups=defaultdict(list)
        for x in a:
            e=x['extra']; groups[str(e.get('question','compare_unspecified') if e.get('item_type')=='compare' else e.get('item_type','unknown'))].append(x)
        out['item_accuracy']={k:acc(v) for k,v in groups.items()}
    if g=='sound_same':
        primary='balanced_acc'; s=acc([x for x in a if x['extra'].get('is_same') is True]); d=acc([x for x in a if x['extra'].get('is_same') is False]); chosen=[x for x in t if x['extra'].get('first_choice_idx') in (0,1)]; out.update(same_accuracy=s,different_accuracy=d,same_choice_rate=ratio(sum(x['extra']['first_choice_idx']==0 for x in chosen),len(chosen))); out[primary]=(s['fraction']+d['fraction'])/2 if s['fraction'] is not None and d['fraction'] is not None else None
    if g=='pic_match': out['transform_errors']=dict(Counter(str(x['extra']['chosen_transform']) for x in t if not x['is_correct_first'] and 'chosen_transform' in x['extra']))
    out['primary_name']=primary; out['primary_value']=out[primary].get('fraction') if isinstance(out[primary],dict) else out[primary]; return out

def analyze_sessions(data):
    rows=[]; groups=defaultdict(list)
    for r in data.get('sessions',[]):
        m=r['metadata']; q=assess(r) if r['valid'] or (r['errors']==['incomplete_completed_session'] and m.get('stopped_early') is True) else {'quality':'pending','reasons':r['errors']}; row={'session_id':r['session_id'],'quality':q,'metrics':None}
        if q['quality']=='eligible':
            t=sorted([x for x in r['trials'] if not x['is_practice']],key=lambda x:x['trial_no']); v=metrics(m['game_id'],t,m['level'],m.get('motor_baseline_ms')); row['metrics']=v
            if m['game_id']=='rule_shift': row['summary_comparison']={'recorded':m['summary'].get('switch_cost_ms'),'computed':v['primary_value'],'note':'시작 문항 및 150ms 미만 제외 기준 차이 가능'}
            if m['game_id'] in ('sign_search','go_nogo') and v['primary_value'] is not None: groups[(m['child_id'],m['game_id'],m['level'],r['korean_date'])].append({'session_id':r['session_id'],'ratio':v[v['primary_name']]})
        rows.append(row)
    return {'sessions':rows,'review_daily_means':[{'child_id':k[0],'game_id':k[1],'level':k[2],'date':k[3],'sessions':v,'mean':mean(x['ratio']['fraction'] for x in v)} for k,v in groups.items()],'conflicts':data.get('conflicting_session_ids',[]),'legacy_analysis':data.get('legacy_analysis')}
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('input'); p.add_argument('--output',default='metrics_result.json'); a=p.parse_args(); result=analyze_sessions(read(a.input)); Path(a.output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8'); print([(r['session_id'],r['quality']['quality']) for r in result['sessions']])
