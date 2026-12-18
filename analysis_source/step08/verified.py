"""24~26 보완: 서버 내부 합성 검증 경계. 운영 연결 금지."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import isfinite
from .recommend import DEMO_TYPES
from .service import internal_mode
from .recommend import order_cards, public_feed, observation_report
from step06.strategies import infer

@dataclass(frozen=True)
class DemoPolicy:
    support_boundary: float
    pattern_boundary: float
    max_age_days: int
    version: str = 'step08-demo-v3'

    def __post_init__(self):
        for value in (self.support_boundary, self.pattern_boundary):
            if type(value) not in (int, float) or not isfinite(value):
                raise ValueError('invalid_boundary')
        if not 0 <= self.support_boundary <= 3 or not 0 <= self.pattern_boundary <= 1:
            raise ValueError('boundary_out_of_range')
        if type(self.max_age_days) is not int or self.max_age_days <= 0:
            raise ValueError('invalid_max_age')


def verified_mode(store, ring, guardian, child, session, policy, now, consent):
    # 호출자가 제공한 점수 대신 해당 아동의 원본 합성 기록에서 직접 추론한다.
    link = store.get_child_link(guardian, child)
    if not link: raise PermissionError('child_not_allowed')
    if consent is not True or not isinstance(session, dict): return None
    if not isinstance(policy, DemoPolicy) or not isinstance(now, datetime) or now.utcoffset() is None: return None
    if session.get('child_id') != child or session.get('synthetic') is not True: return None
    if link.get('grade_conflict') or session.get('grade') != link.get('grade'): return None
    try:
        started = datetime.fromisoformat(session['started_at'].replace('Z','+00:00'))
        age = now - started
        if age < timedelta(0) or age > timedelta(days=policy.max_age_days): return None
        result = infer(session)
    except (ValueError, TypeError, KeyError, OSError, IndexError, AttributeError, OverflowError, RuntimeError): return None
    return internal_mode(store, ring, guardian, child, result, consent=True,
                         support_boundary=policy.support_boundary, pattern_boundary=policy.pattern_boundary)


def feed_with_audit(cards, region, mode, limit=20, short_opt_in=False, **kwargs):
    # 부족 시 비율을 숨기지 않는다. 감사값은 공개 응답에 넣지 않는다.
    ordered = order_cards(cards, region, mode, limit, short_opt_in, **kwargs)
    types = kwargs.get('types') or DEMO_TYPES
    count = sum(types.get(c['type']) == 'bridge' for c in ordered)
    target = {'Q1':.30,'Q2':.25}.get(mode)
    from math import floor
    expected = floor(len(ordered)*target+.5) if target is not None else None
    return public_feed(ordered), dict(total=len(ordered), bridge_count=count,
        actual_ratio=count/len(ordered) if ordered else None, target_ratio=target,
        reason='empty_catalog' if not ordered else ('card_mix_shortage' if expected is not None and count != expected else None))
