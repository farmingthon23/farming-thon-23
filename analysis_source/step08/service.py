"""기존 암호화 저장소를 재사용하는 개발용 내부 연결."""
from app.guardian import AtomicSignup, SqliteChildLinkStore, EncryptedSupportProfileStore
from guardian_signup.service import GuardianSignupService
from edu_api16.score_crypto import EncryptedScore, decrypt_score
from edu_api16.errors import DecryptionError, KeyUnavailableError
from .recommend import DemoCalculator, high, quadrant, order_cards, public_feed

VERSION='step08-demo-only-v1'
def demo_signup(store, ring):
    return AtomicSignup(store,GuardianSignupService(SqliteChildLinkStore(store),EncryptedSupportProfileStore(store,lambda:ring,VERSION),DemoCalculator()))

def internal_mode(store, ring, guardian, child, inference, consent=False, support_boundary=None, pattern_boundary=None):
    if not store.get_child_link(guardian,child): raise PermissionError('child_not_allowed')
    if consent is not True: return None
    row=store.get_support_score_row(child,guardian)
    if not row or row['status']!='computed' or row['rule_version']!=VERSION: return None
    if not isinstance(inference,dict): return None
    if inference.get('valid') is not True or inference.get('model_version')!='step06-demo-v1': return None
    try:
        score=decrypt_score(ring,EncryptedScore(row['score_ct'],row['score_nonce'],row['key_version']),child_id=child,guardian_user_id=guardian,rule_version=VERSION)
    except (DecryptionError,KeyUnavailableError,ValueError,TypeError): return None
    return quadrant(high(score,support_boundary),high(inference.get('anomaly_score'),pattern_boundary))

def feed_for(store, guardian, child, cards, region, mode=None, consent=False):
    if not store.get_child_link(guardian,child): raise PermissionError('child_not_allowed')
    return public_feed(order_cards(cards,region,mode if consent is True else None))
