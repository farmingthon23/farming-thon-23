from collections import defaultdict
import math, json

GROUP = ('child_id','grade','game_id','game_type','difficulty','measurement')

def preprocess(rows):
    # 이벤트 ID 충돌은 어느 쪽도 신뢰하지 않는다.
    buckets = defaultdict(list)
    excluded = []
    for r in rows:
        if not isinstance(r, dict) or not isinstance(r.get('event_id'), str) or not r['event_id']:
            excluded.append('invalid_id'); continue
        buckets[r['event_id']].append(r)
    valid = []
    for items in buckets.values():
        if len({json.dumps(r, sort_keys=True) for r in items}) > 1:
            excluded.extend(['conflict'] * len(items)); continue
        excluded.extend(['duplicate'] * (len(items)-1))
        r = items[0]
        if not all(isinstance(r.get(k),str) and r[k] for k in (*GROUP,'session_id','question_id')) or r['grade'] not in ('1','2','3') or type(r.get('order')) is not int or r['order'] < 0 or r.get('kind') not in ('shown','answer','hint','error') or type(r.get('practice')) is not bool or r.get('status') not in ('completed','aborted'):
            excluded.append('invalid_fields'); continue
        if r['kind']=='answer':
            t=r.get('reaction_ms')
            if type(r.get('correct')) is not bool or (t is not None and (type(t) not in (int,float) or not math.isfinite(t) or t<0)):
                excluded.append('invalid_answer'); continue
        if r['kind']=='error' and not isinstance(r.get('error_type'),str):
            excluded.append('invalid_error'); continue
        valid.append(r)
    # 한 판의 메타데이터와 종료 상태가 일치해야 한다.
    sessions=defaultdict(list)
    for r in valid: sessions[r['session_id']].append(r)
    clean=[]; aborted=[]
    for sid, items in sessions.items():
        if len({tuple(r[k] for k in GROUP)+ (r['status'],) for r in items}) != 1 or len({r['order'] for r in items})!=len(items):
            excluded.extend(['session_conflict']*len(items)); continue
        if items[0]['status']=='aborted': aborted.append(sid)
        for r in items:
            if r['practice']: excluded.append('practice')
            else: clean.append(r)
    return {'events':sorted(clean,key=lambda r:(r['session_id'],r['order'])), 'excluded':excluded,'aborted_sessions':sorted(aborted)}
