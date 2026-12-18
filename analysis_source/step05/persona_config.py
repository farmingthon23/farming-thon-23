"""합성 시험 설정 검증. 실제 아동 분류나 게임 기록 생성은 하지 않는다."""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BOUNDS = {
    **{k:(0,1) for k in ('first_correct_probability','hint_probability','retry_probability','hint_improvement_probability','target_error_repeat_probability','step_load_penalty','memory_load_penalty','target_task_penalty')},
    'reaction_center_ms':(0, None), 'reaction_spread_ms':(0,None),
    'daily_probability_shift':(-1,1), 'daily_time_multiplier':(.01,None),
}

def read_config(name):
    return json.loads((ROOT/name).read_text(encoding='utf8'))

def validate(personas, games):
    # 범위와 게임 적용 조건을 검사하고 잘못된 설정은 즉시 거부한다.
    expected={f'{g}{t}' for g in (1,2,3) for t in 'ABC'}
    codes=[p['code'] for p in personas]
    if len(codes)!=9 or set(codes)!=expected:
        raise ValueError('페르소나 중복 또는 누락')
    registry={(g['game_id'],g['variant_id']):g for g in games}
    if len(registry)!=len(games): raise ValueError('게임 유형 중복')
    for p in personas:
        if type(p['grade']) is not int or p['code']!=f"{p['grade']}{p['behavior']}": raise ValueError('학년/행동 유형 불일치')
        if set(p) != set(BOUNDS)|{'code','grade','behavior','task_profile','target'}: raise ValueError('허용되지 않은 설정')
        for k,(lo,hi) in BOUNDS.items():
            a,b=p[k]
            if any(type(x) not in (int,float) or not math.isfinite(x) for x in (a,b)) or a>b or a<lo or (hi is not None and b>hi): raise ValueError(f'{p["code"]}: {k} 범위 오류')
        t=p['target']; game=registry.get((t['game_id'],t['variant_id']))
        if game is None: raise ValueError('존재하지 않는 게임 유형')
        if t['error'] not in game['observable_errors']: raise ValueError('관찰 불가능한 오류')
        validate_game_probabilities(p,game)
    return {'count':len(codes),'duplicates':len(codes)-len(set(codes)),'missing':sorted(expected-set(codes))}

def validate_game_probabilities(p,game):
    for field,flag in [('hint_probability','hint_allowed'),('retry_probability','retry_allowed'),('hint_improvement_probability','hint_allowed')]:
        if not game[flag] and p[field][1]!=0: raise ValueError(f'허용하지 않는 {field}')

def for_game(p,game):
    # 도움 기능이 없는 게임에서는 해당 확률을 적용하지 않는다. 원본 설정은 유지한다.
    result=dict(p)
    if not game['hint_allowed']:
        result['hint_probability']=[0,0]; result['hint_improvement_probability']=[0,0]
    if not game['retry_allowed']: result['retry_probability']=[0,0]
    validate_game_probabilities(result,game)
    return result

if __name__=='__main__':
    ps=read_config('personas.json')['personas']; gs=read_config('games_test.json')['games']
    print(json.dumps(validate(ps,gs),ensure_ascii=False))
    for p in ps: print(p['code'],p['first_correct_probability'],p['reaction_center_ms'])
