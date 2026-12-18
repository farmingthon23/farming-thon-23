"""Synthetic-only policy. No production classification is enabled."""
from datetime import datetime, timedelta, timezone
from ..ml.step05.session_reader import normalize
from ..ml.step05.metrics08 import analyze_sessions
from ..ml.step05.supplement05 import repeated_errors
from ..adapters.risk_model import predict

def classify(sessions, support_score, now):
    if type(support_score) is not int or not 0 <= support_score <= 3: return None
    try:
        if len(sessions) != 2: return None
        sessions = sorted(sessions, key=lambda s:s['session_no_game'])
        first, second = sessions
        if [s['session_no_game'] for s in sessions] != [1,2]: return None
        if first['session_id']==second['session_id']: return None
        for s in sessions:
            if s.get('synthetic') is not True or any(s[k]!=first[k] for k in ('child_id','grade','game_id','level','app_version','schema_version')): return None
            if s['status']!='completed': return None
        dates=[datetime.fromisoformat(s['started_at'].replace('Z','+00:00')) for s in sessions]
        if any(d.utcoffset() is None or not timedelta(0)<=now-d<=timedelta(days=7) for d in dates): return None
        if dates[0].astimezone(timezone(timedelta(hours=9))).date() >= dates[1].astimezone(timezone(timedelta(hours=9))).date(): return None
        rows=[normalize(s) for s in sessions]
        metrics=[x['metrics'] for x in analyze_sessions({'sessions':rows})['sessions']]
        if any(m is None for m in metrics): return None
        result=predict(first)
        if not result.get('valid'): return None
        repeat=repeated_errors(metrics)>0
        # Demo only: require corroborating repeated errors and >= 30% first errors on both days.
        observed=repeat and all(m['acc_first']['fraction'] is not None and m['acc_first']['fraction']<=.7 for m in metrics)
        unusual=result['unusual_pattern']
        if observed != unusual: return None
        return {(True,True):'Q1',(False,True):'Q2',(True,False):'Q3',(False,False):'Q4'}[support_score>=2,observed]
    except Exception: return None

def safe_report(data):
    # No arbitrary strings, nested objects or IDs from caller are exposed.
    out={}
    for k in ('session_count','hint_resolved_count'):
        v=data.get(k); out[k]=v if type(v) is int and 0<=v<=100000 else None
    v=data.get('level'); out['level']=v if type(v) is int and 1<=v<=10 else None
    return out
