"""24~26번 개발용 순수 함수. 운영 산식은 미확정이다."""
from dataclasses import dataclass, field
from math import isfinite, floor
from guardian_signup.ports import ScoreResult
from urllib.parse import urlsplit

@dataclass(frozen=True)
class DemoCalculator:
    # 시험용 가중치이며 실제 복지 자격과 무관하다.
    weights: tuple = (('voucher', 1), ('care_gap', 2))
    cap: int = 3
    def compute(self, data):
        weights=dict(self.weights)
        if data.state != "selected" or not data.codes or not set(data.codes)<=weights.keys():
            return ScoreResult('not_computed')
        return ScoreResult('computed', min(self.cap,sum(weights[k] for k in set(data.codes))))

def high(value, boundary, inclusive=True):
    if value is None or boundary is None or isinstance(value,bool) or isinstance(boundary,bool): return None
    try:
        if not isfinite(value) or not isfinite(boundary): return None
        return value >= boundary if inclusive else value > boundary
    except (TypeError,ValueError): return None

def quadrant(support, pattern):
    # 첫 축은 사회보장, 두 번째 축은 특이 패턴이다.
    if type(support) is not bool or type(pattern) is not bool: return None
    return {(True,True):'Q1',(False,True):'Q2',(True,False):'Q3',(False,False):'Q4'}[support,pattern]

KEYS=('id','type','title','summary','regionCode','tags','targetUrl','institutionName')
# local_edu 외에는 팀 계약 확인 전 개발용 코드만 사용한다.
DEMO_TYPES={'local_edu':'local','demo_free':'free','demo_bridge':'bridge','demo_short':'short'}

def order_cards(cards, region, mode, limit=20, short_opt_in=False, types=None, allowed_hosts=None, allowed_tags=None):
    if mode not in (None,'Q1','Q2','Q3','Q4'): raise ValueError('invalid_mode')
    if type(limit) is not int or not 0<=limit<=100: raise ValueError('invalid_limit')
    types=types or DEMO_TYPES
    seen=set(); pools={k:[] for k in ('local','free','bridge','short')}
    for c in cards:
        if not isinstance(c,dict) or not all(k in c for k in KEYS): continue
        if not all(isinstance(c[k],str) for k in KEYS if k!='tags') or not isinstance(c['tags'],list) or not all(isinstance(t,str) for t in c['tags']): continue
        kind=types.get(c['type'])
        try: u=urlsplit(c['targetUrl']); host=u.hostname; port=u.port
        except ValueError: continue
        if allowed_hosts is not None and host not in allowed_hosts: continue
        if allowed_tags is not None and not set(c['tags']) <= set(allowed_tags): continue
        if any(t in {'voucher','care_gap','Q1','Q2','Q3','Q4'} for t in c['tags']): continue
        if any(ord(ch)<33 or ord(ch)==127 or ch=='\\' for ch in c['targetUrl']): continue
        if not c['id'].strip() or c['id'] in seen or c['regionCode']!=region or c.get('available',True) is not True or kind not in pools: continue
        if port not in (None,443) or u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment: continue
        if kind=='short' and not short_opt_in: continue
        seen.add(c['id']); pools[kind].append({k:c[k] for k in KEYS})
    if mode is None: return pools['local'][:limit]
    priority=['free','local'] if mode in ('Q1','Q3') else ['local','free']
    if short_opt_in: priority.insert(0,'short')
    others=[c for k in priority for c in pools[k]]
    if mode not in ('Q1','Q2'): return (others+pools['bridge'])[:limit]
    # 개발용 반올림: 가장 가까운 정수, 부족하면 복제하지 않는다.
    total=min(limit,len(others)+len(pools['bridge'])); share=.30 if mode=='Q1' else .25
    n=min(len(pools['bridge']),floor(total*share+.5)); n=max(n,total-len(others))
    bridge=pools['bridge'][:n]; rest=others[:total-n]; result=[]
    for i in range(total):
        if bridge and (not rest or floor((i+1)*n/total)>floor(i*n/total)): result.append(bridge.pop(0))
        elif rest: result.append(rest.pop(0))
    return result

def public_feed(cards):
    return {'cards':[{k:c[k] for k in KEYS} for c in cards]}

def developer_feed(cards,mode):
    # 내부 시험 호출 전용. HTTP 요청에서 개발 모드를 켜지 않는다.
    if mode not in (None,'Q1','Q2','Q3','Q4'): raise ValueError('invalid_mode')
    return {**public_feed(cards),**({'mode':mode} if mode else {})}

def observation_report(observations):
    # 허용된 관찰값만 전달한다. 없는 기록은 0으로 대체하지 않는다.
    keys=('level','session_count','recent_date','domain_observations','hint_resolved_count')
    return {k:observations.get(k) for k in keys}
