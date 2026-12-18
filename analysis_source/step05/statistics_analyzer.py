from collections import defaultdict, Counter
from statistics import median, pstdev, mean
from .preprocessor import GROUP

def ratio(n,d):
    # 분모가 없으면 0이 아니라 계산 불가로 기록한다.
    return {'numerator':n,'denominator':d,'percent':100*n/d if d else None,'fraction':n/d if d else None}

def summarize(events):
    questions=defaultdict(list); errors=Counter(); error_sessions=defaultdict(set)
    for r in events:
        questions[(r['session_id'],r['question_id'])].append(r)
        if r['kind']=='error':
            errors[r['error_type']]+=1; error_sessions[r['error_type']].add(r['session_id'])
    first=[]; times=[]; hints=retries=success=attempts=missing=0
    for records in questions.values():
        answers=[r for r in sorted(records,key=lambda r:r['order']) if r['kind']=='answer']
        hints+=any(r['kind']=='hint' for r in records)
        retries+=len(answers)>1; attempts+=len(answers)
        if answers:
            first.append(answers[0]['correct']); success+=answers[-1]['correct']
            t=answers[0].get('reaction_ms')
            if t is not None: times.append(t)
            else: missing+=1
    n=len(questions)
    return {'question_count':n,'answer_count':attempts,'no_first_answer':n-len(first),'missing_first_time':missing,'time_count':len(times),'mean_ms':mean(times) if times else None,'median_ms':median(times) if times else None,'population_sd_ms':pstdev(times) if times else None,'first_wrong_rate':ratio(first.count(False),len(first)),'hint_rate':ratio(hints,n),'retry_rate':ratio(retries,n),'final_success_rate':ratio(success,n),'error_counts':dict(errors),'error_session_counts':{k:len(v) for k,v in error_sessions.items()},'repeated_error_types':sum(len(v)>1 for v in error_sessions.values())}

def analyze(prepared):
    # 중도 종료는 별도 보존하고 완료 판의 비교 통계에는 섞지 않는다.
    groups=defaultdict(list); sessions=defaultdict(list)
    for r in prepared['events']:
        sessions[r['session_id']].append(r)
        if r['status']=='completed': groups[tuple(r[k] for k in GROUP)].append(r)
    return {'groups':[{'group':dict(zip(GROUP,k)),**summarize(v)} for k,v in sorted(groups.items())], 'sessions':{k:{'status':v[0]['status'],**summarize(v)} for k,v in sessions.items()},'excluded':dict(Counter(prepared['excluded'])),'aborted_sessions':prepared['aborted_sessions']}
