"""한 판과 별도 합성 이력을 구분한다. 운영 기준은 미승인 상태다."""
from datetime import datetime, timezone, timedelta
import random
from ..ml.step05.session_reader import normalize
from ..ml.step05.metrics08 import analyze_sessions
from ..ml.step05.supplement05 import domain19
from ..ml.step05.analysis05 import zscore
from ..strategies.step08_policy import classify

KST = timezone(timedelta(hours=9))
# 합성 단위 시험에만 쓰는 기준. 실측 규준으로 사용하지 않는다.
REFERENCE = dict(status='provisional',median=.8,mad=.15)
LINK = 'https://www.parents.go.kr/'
TITLES = ['배움의 첫걸음','내일을 그리는 교실','한 페이지, 더 넓은 세상','오늘은 뭐 하고 놀까?',
          '손으로 배우는 기술','좋아하는 게 늘어나는 곳','동네에서 만나는 캠퍼스','한마디부터, 새로운 언어',
          '왜? 에서 시작하는 과학','정답 대신, 나만의 도전','작은 학교, 큰 발견','학교 밖에도 교실이 있어요',
          '어떤 설명이 더 잘 맞을까?','공부가 낯설 땐, 어디서부터?','아이에게 맞는 도움을 찾고 싶다면']
TAGS = 'basics future reading play hands hobby community language science challenge local activities explanation coaching agency'.split()

def facts(sessions):
    out = []
    for s in sessions:
        r = normalize(s)
        m = analyze_sessions({'sessions':[r]})['sessions'][0]['metrics']
        if m and s['status']=='completed' and r['korean_date']:
            out.append((s,r['korean_date'],m))
    return out

def decide(history, support, now):
    # 서버가 생성한 별도 이력만 받는다. 브라우저 입력은 합성 분류로 승격하지 않는다.
    if not history or len(history)!=4 or len({s['session_id'] for s in history})!=4:
        return None
    rows = []
    for s,day,m in facts(history):
        age = now-datetime.fromisoformat(s['started_at'])
        if not (timedelta()<=age<=timedelta(days=7) and s.get('synthetic') is True
                and s['child_id']==history[0]['child_id'] and s['grade']==3 and s['level']==1
                and s['app_version']=='synthetic09' and s['schema_version']=='0.2.0'):
            return None
        rows.append(dict(game_id=s['game_id'],date=day,status='completed',level=1,
                         session_no_game=s['session_no_game'],z=zscore(m['primary_value'],REFERENCE,'acc_first')))
    games = ['seq_tap','digit_back']
    if {(r['game_id'],r['session_no_game']) for r in rows}!={(g,i) for g in games for i in [1,2]}:
        return None
    repeat = domain19(rows,games)
    if repeat['insufficient_data']: return None
    q = classify([s for s in history if s['game_id']=='seq_tap'],support,now)
    if q is None or (q in ('Q1','Q2')) != repeat['domain_signal']: return None
    return q

def report(records):
    # 원본이나 중첩 분석 객체를 전달하지 않고 관찰값만 새로 구성한다.
    items=facts(records)
    latest=max(items,key=lambda x:x[0]['started_at']) if items else None
    skipped=[]
    for s in records:
        if s['status']!='completed':
            skipped.append('중도 종료')
        elif not any(t[0] is s for t in items):
            q=analyze_sessions({'sessions':[normalize(s)]})['sessions'][0]['quality']
            skipped.append('빠른 입력이 많아 보류' if 'fast' in q.get('reasons',[]) else '기록 품질 확인 필요')
    return dict(received=len(records),held=len(skipped),notice=skipped[-1] if skipped else None,sessionCount=len(items), recentDate=latest[1] if latest else None,
                level=latest[0]['level'] if latest else None,
                hintResolved=sum(m['help_gain']['numerator'] for s,d,m in items if m['help_gain']) if items else None)

def card(i,kind,title,tag):
    return dict(id=i,type=kind,title=title,summary='보호자가 선택해서 살펴보는 학습 자료',
                regionCode='demo',tags=[tag],targetUrl=LINK,institutionName='학부모On누리')

def catalog():
    return [card(f'card-{i:02}', 'learning-guide' if i>12 else 'education',t,tag)
            for i,(t,tag) in enumerate(zip(TITLES,TAGS),1)]

def weight(c,q):
    # 우선순위는 서버 안에서만 사용한다. 합성 반복 관찰에 따라 설명·코칭을 앞쪽에 둔다.
    tag=c['tags'][0]
    if q in ('Q1','Q2'):
        return {'explanation':4,'coaching':3,'basics':3,'hands':2,'play':2}.get(tag,1)
    return 1

def rank(cards,q,limit=20):
    if q not in (None,'Q1','Q2','Q3','Q4'): raise ValueError('invalid group')
    unique={c['id']:c for c in cards}
    guides=[c for c in unique.values() if c['type']=='learning-guide']
    rest=[c for c in unique.values() if c['type']!='learning-guide']
    preferred='free' if q in ('Q1','Q3') else 'education'
    rest.sort(key=lambda c:(c['type']!=preferred,-weight(c,q),c['id']))
    guides.sort(key=lambda c:(-weight(c,q),c['id']))
    if q not in ('Q1','Q2'): return (rest+guides)[:limit]
    ratio=.30 if q=='Q1' else .25
    total=min(limit,len(unique),round(len(guides)/ratio),round(len(rest)/(1-ratio)))
    if not total: return (rest+guides)[:limit]
    n=min(len(guides),round(total*ratio))
    total=min(total,len(rest)+n)
    return [(guides if (i+1)*n//total>i*n//total else rest).pop(0) for i in range(total)]
