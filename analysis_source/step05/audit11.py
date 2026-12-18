"""11번: 개발자용 검산. 원본 및 기존 품질 기준은 변경하지 않는다."""
import argparse,json,math
from pathlib import Path
from statistics import median
from collections import Counter
from .session_reader import read,DOMAINS
from .quality07 import assess
from .metrics08 import metrics
ROOT=Path(__file__).resolve().parent

def audit(r):
    m=r['metadata']; q=assess(r); t=[x for x in r['trials'] if x['is_practice'] is False]; n=len(t)
    # 품질 제외 판도 형식 검산용 원시 집계는 표시하되 분석 지표로 사용하지 않는다.
    first=sum(x['is_correct_first'] for x in t); hints=sum(x['hint_count']>0 for x in t); retry=sum(x['retry_count']>0 for x in t)
    times=[x['rt_ms'] for x in t if x['rt_ms'] is not None]; tags=Counter(k for x in t for k in x['error_tags_unique']); loads=[x['load'] for x in t if isinstance(x['load'],(int,float))]
    raw={'n_trials':n,'accuracy_rate':first/n if n else None,'hint_rate':hints/n if n else None,'rt_median_ms':median(times) if times else None,'max_load':max(loads,default=None),'top_error_type':tags.most_common(1)[0][0] if tags else None}
    v=metrics(m['game_id'],t,m['level'],m.get('motor_baseline_ms')) if q['quality']=='eligible' else None
    # 원본 비율은 0~1, 시간은 ms. 반올림 오차만 허용한다.
    def compare(k,recorded,computed):
        numeric=type(recorded) in (int,float) and type(computed) in (int,float)
        return {'field':k,'recorded':recorded,'computed':computed,'difference':computed-recorded if numeric else None,'status':'missing' if recorded is None or computed is None else 'match' if (math.isclose(recorded,computed,abs_tol=.0005,rel_tol=0) if numeric else recorded==computed) else 'different'}
    comparisons=[compare(k,m['summary'][k],raw[k]) for k in raw if k in m['summary']]
    if 'switch_cost_ms' in m['summary']: comparisons.append(compare('switch_cost_ms',m['summary']['switch_cost_ms'],v['switch_cost_ms'] if v else None))
    comparisons.append(compare('passed',q['recorded_passed'],q['recomputed_passed']))
    return {'metadata':{k:m.get(k) for k in ('game_id','grade','form_id','level','session_no_game','session_no_overall','status')},'grade_for_comparison':r['grade_for_comparison'],'quality':q['quality'],'reasons':q['reasons'],'pending':q['pending'],'input_errors':q['input_errors'],'counts':{'played':n,'practice':r['recorded_practice_trials'],'first_wrong':n-first,'hint_trials':hints,'retry_trials':retry,'final_success':sum(x['result'] in ('correct_first','correct_after_hint','correct_after_retry') for x in t)},'raw_diagnostic':raw,'eligible_metrics':v,'comparison':comparisons}

def inspect(path):
    d=read(path)
    return {'format':d['format'],'sessions':[audit(r) for r in d.get('sessions',[])], 'legacy_analysis':d.get('legacy_analysis'),'status':d.get('status'),'conflicts':d.get('conflicting_session_ids',[])}

def run():
    samples={p.stem:inspect(p) for p in sorted((ROOT/'analyzer_samples').glob('*.session.json'))}
    return {'robot_game_logs':samples,'game_status':{g:{'synthetic_test':'passed in step09','robot_log':'checked' if g in ('seq_tap','rule_shift') else 'missing','screen':'unverified'} for g in DOMAINS},'legacy_format':inspect(ROOT/'sample.json')['format'],'screen':'not available in supplied project'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--input');p.add_argument('--output',default='audit11_result.json');a=p.parse_args(); result=inspect(a.input) if a.input else run();Path(a.output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(result,ensure_ascii=False,indent=2))
