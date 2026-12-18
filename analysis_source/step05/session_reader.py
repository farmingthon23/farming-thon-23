"""06번: 실제 세션을 이벤트로 꾸며내지 않고 별도 경로로 읽는다."""
import json
from pathlib import Path
from datetime import datetime, timezone, timedelta
from collections import Counter, defaultdict
from copy import deepcopy
from .data_loader import load
from .preprocessor import preprocess
from .statistics_analyzer import analyze
from .feature_extractor import extract

DOMAINS = dict(seq_tap='working_memory', digit_back='working_memory', sign_search='attention', go_nogo='attention', pattern_pick='reasoning', rule_shift='reasoning', word_pic='learning', num_sense='learning', sound_same='perception', pic_match='perception')
FIELDS = 'session_id child_id grade game_id domain started_at duration_ms level form_id session_no_overall session_no_game status level_result device app_version motor_baseline_ms summary trials'.split()
TRIAL_FIELDS = 'trial_no item_id is_practice level load load_unit presented_at_ms input_enabled_at_ms rt_ms result wrong_count hint_count hint_level_max retry_count rt_after_help_ms error_type extra'.split()
PRIVATE = {'name','childName','child_name','nickname','birthdate','birth_date','birth_year','birth_month','birthDate','phone','email','contact','regionCode','supportTags','consentSigned'}

def clean(x):
    # 분석 출력에는 가입 개인정보를 복사하지 않는다.
    if isinstance(x,dict): return {k:clean(v) for k,v in x.items() if k not in PRIVATE}
    if isinstance(x,list): return [clean(v) for v in x]
    return x

def kind(data):
    if isinstance(data,dict) and ('session_id' in data or 'trials' in data): return 'session_object'
    if isinstance(data,list) and data and all(isinstance(x,dict) for x in data):
        if all('session_id' in x and ('trials' in x or 'level_result' in x) for x in data): return 'session_array'
        if all('event_id' in x or 'kind' in x for x in data): return 'legacy_events'
        if all('type' in x and 'payload' in x for x in data): return 'raw_game_events'
    if data == []: return 'legacy_events'
    raise ValueError('지원하지 않는 JSON: 가입/피드/혼합/부분 객체 확인 필요')

def integer(v, low=0): return type(v) is int and v>=low

def grade_value(v):
    if type(v) is int and v in (1,2,3): return v
    if isinstance(v,str) and v in ('1','2','3'): return int(v)
    return None

def normalize(s, accounts=None):
    errors=[]; warnings=[]
    for k in FIELDS:
        if k not in s: errors.append('missing:'+k)
    for k in ('session_id','child_id'):
        if not isinstance(s.get(k),str) or not s[k]: errors.append('invalid:'+k)
    game=s.get('game_id'); level=s.get('level')
    if not isinstance(game,str) or game not in DOMAINS: errors.append('unsupported_game')
    elif s.get('domain')!=DOMAINS[game]: errors.append('domain_mismatch')
    if not integer(level,1) or level>10: errors.append('invalid:level')
    if s.get('form_id') not in ('A','B','C'): errors.append('invalid:form_id')
    for k in ('session_no_overall','session_no_game'):
        if not integer(s.get(k),1): errors.append('invalid:'+k)
    if s.get('status') not in ('completed','abandoned'): errors.append('invalid:status')
    if not isinstance(s.get('duration_ms'),(int,float)) or isinstance(s.get('duration_ms'),bool) or s['duration_ms']<0: errors.append('invalid:duration_ms')
    for k in ('device','summary','level_result'):
        if not isinstance(s.get(k),dict): errors.append('invalid:'+k)
    date=None
    try:
        dt=datetime.fromisoformat(s['started_at'].replace('Z','+00:00'))
        if dt.tzinfo is None: warnings.append('timezone_missing')
        else: date=dt.astimezone(timezone(timedelta(hours=9))).date().isoformat()
    except (KeyError,ValueError,TypeError,AttributeError): errors.append('invalid:started_at')
    grade=grade_value(s.get('grade')); approved=(accounts or {}).get(s.get('child_id')) if isinstance(s.get('child_id'),str) else None
    if approved is not None:
        mapped=grade_value(approved)
        if mapped is None: warnings.append('invalid_account_grade')
        elif grade is None and s.get('grade') is None: grade=mapped
        elif grade!=mapped: errors.append('account_grade_conflict')
    if grade is None: warnings.append('grade_comparison_deferred')
    lr=s.get('level_result'); lr=lr if isinstance(lr,dict) else {}
    counts={}
    for k in ('expected_trials','played_trials'):
        counts[k]=s.get(k,lr.get(k))
        if not integer(counts[k],1 if k=='expected_trials' else 0): errors.append('invalid:'+k)
        if k in s and k in lr and s[k]!=lr[k]: errors.append('conflict:'+k)
    trials=s.get('trials'); normalized=[]; seen=set(); tags=Counter()
    if not isinstance(trials,list): errors.append('invalid:trials'); trials=[]
    for i,t in enumerate(trials):
        if not isinstance(t,dict): errors.append(f'trial[{i}]:invalid'); continue
        for k in TRIAL_FIELDS:
            if k not in t: errors.append(f'trial[{i}]:missing:{k}')
        no=t.get('trial_no')
        if not integer(no,1): errors.append(f'trial[{i}]:invalid_no')
        elif no in seen: errors.append('duplicate_trial_no')
        else: seen.add(no)
        if t.get('level')!=level: errors.append('trial_level_mismatch')
        if type(t.get('is_practice')) is not bool: errors.append('invalid:is_practice')
        if not isinstance(t.get('item_id'),str) or not t['item_id']: errors.append('invalid:item_id')
        first=t.get('is_correct_first',t.get('first_attempt_correct'))
        if 'is_correct_first' in t and 'first_attempt_correct' in t and t['is_correct_first']!=t['first_attempt_correct']: errors.append('first_correct_conflict')
        if type(first) is not bool: errors.append('invalid:first_correct')
        extra=t.get('extra'); extra=extra if isinstance(extra,dict) else {}
        if not isinstance(t.get('extra'),dict): errors.append('invalid:extra')
        union=[]
        for value in (t.get('error_type'),extra.get('error_type',[])):
            if not isinstance(value,list) or not all(isinstance(a,str) for a in value): errors.append('invalid:error_type')
            else: union.extend(value)
        union=sorted(set(union))
        if t.get('is_practice') is False: tags.update(union)
        for k in ('wrong_count','hint_count','hint_level_max','retry_count'):
            if not integer(t.get(k)): errors.append('invalid:'+k)
        for k in ('rt_ms','rt_after_help_ms','presented_at_ms','input_enabled_at_ms'):
            v=t.get(k)
            if v is not None and (type(v) not in (int,float) or v<0): errors.append('invalid:'+k)
        row=clean(deepcopy(t)); row['is_correct_first']=first; row['error_tags_unique']=union; normalized.append(row)
    played=sum(t.get('is_practice') is False for t in normalized)
    if played!=counts['played_trials']: errors.append('played_trials_mismatch')
    if integer(counts['expected_trials']) and played>counts['expected_trials']: errors.append('too_many_trials')
    if s.get('status')=='completed' and played!=counts['expected_trials']: errors.append('incomplete_completed_session')
    return {'session_id':s.get('session_id'),'valid':not errors,'errors':errors,'warnings':warnings,'metadata':clean({k:v for k,v in s.items() if k!='trials'}),'grade_for_comparison':grade,'korean_date':date,**counts,'recorded_evaluation_trials':played,'recorded_practice_trials':sum(t.get('is_practice') is True for t in normalized),'error_tag_trial_counts':dict(tags),'trials':normalized}

def read(path, accounts=None):
    data=json.loads(Path(path).read_text(encoding='utf-8-sig')); fmt=kind(data)
    if fmt=='legacy_events':
        report=analyze(preprocess(load(path))); report['feature_candidates']=extract(report); return {'format':fmt,'legacy_analysis':report}
    if fmt=='raw_game_events': return {'format':fmt,'status':'unsupported_for_analysis','reason':'세션 원본 필요; 이벤트를 임의 생성/변환하지 않음'}
    groups=defaultdict(list)
    for i,s in enumerate([data] if fmt=='session_object' else data):
        sid=s.get('session_id'); groups[('id',sid) if isinstance(sid,str) and sid else ('missing',i)].append(s)
    results=[]; conflicts=[]; duplicates=0
    for key,rows in groups.items():
        if len({json.dumps(r,sort_keys=True,ensure_ascii=False) for r in rows})>1: conflicts.append(key[1]); continue
        duplicates+=len(rows)-1; results.append(normalize(rows[0],accounts))
    return {'format':fmt,'duplicates':duplicates,'conflicting_session_ids':conflicts,'sessions':results,'valid_sessions':sum(r['valid'] for r in results)}
