"""점수 암호화 단위 시험 — DB·서비스 키 없이 일회용 키로 실행된다."""
import base64
import dataclasses
import os
from decimal import Decimal

import pytest

from edu_api16.errors import DecryptionError, KeyUnavailableError
from edu_api16.score_crypto import KeyRing, decrypt_score, encrypt_score
from edu_api16.score_rules import PendingRule, ScoreResult

KW = dict(child_id="anon-test-001", guardian_user_id="11111111-1111-4111-8111-111111111111", rule_version="dev-0")
SECRET = Decimal("73.125")      # 합성 값. 실제 점수 아님


def test_roundtrip(make_ring):
    ring = make_ring()
    enc = encrypt_score(ring, SECRET, **KW)
    assert decrypt_score(ring, enc, **KW) == SECRET


def test_ciphertext_has_no_plaintext(make_ring):
    enc = encrypt_score(make_ring(), SECRET, **KW)
    assert b"73.125" not in enc.ciphertext and b"score" not in enc.ciphertext


def test_nonce_is_unique_per_encryption(make_ring):
    ring = make_ring()
    assert len({encrypt_score(ring, SECRET, **KW).nonce for _ in range(50)}) == 50


def test_wrong_key_rejected(make_ring):
    enc = encrypt_score(make_ring(("v1",)), SECRET, **KW)
    with pytest.raises(DecryptionError):
        decrypt_score(make_ring(("v1",)), enc, **KW)          # 같은 버전 이름, 다른 키


def test_unknown_key_version_is_unavailable(make_ring):
    enc = encrypt_score(make_ring(("v1",)), SECRET, **KW)
    with pytest.raises(KeyUnavailableError):
        decrypt_score(make_ring(("v9",)), enc, **KW)


def test_missing_key_env_rejected():
    with pytest.raises(KeyUnavailableError):
        KeyRing.from_env({})
    with pytest.raises(KeyUnavailableError):
        KeyRing.from_env({"EDU_SCORE_KEYS": "v1:" + base64.b64encode(os.urandom(32)).decode()})  # 활성 버전 누락


def test_bad_key_format_message_does_not_leak_key():
    leaked = base64.b64encode(b"short-key").decode()
    with pytest.raises(KeyUnavailableError) as ei:
        KeyRing.from_env({"EDU_SCORE_KEYS": f"v1:{leaked}", "EDU_SCORE_ACTIVE_KEY": "v1"})
    assert leaked not in str(ei.value)


def test_keyring_repr_hides_key_bytes(make_ring):
    ring = make_ring()
    key_b64 = base64.b64encode(ring.get("v1")).decode()
    assert key_b64 not in repr(ring) and key_b64 not in str(ring)


def test_from_env_roundtrip():
    k1, k2 = os.urandom(32), os.urandom(32)
    env = {"EDU_SCORE_KEYS": f"v1:{base64.b64encode(k1).decode()},v2:{base64.b64encode(k2).decode()}",
           "EDU_SCORE_ACTIVE_KEY": "v2"}
    ring = KeyRing.from_env(env)
    enc = encrypt_score(ring, 5, **KW)
    assert enc.key_version == "v2" and decrypt_score(ring, enc, **KW) == 5


def test_key_rotation_old_ciphertext_still_readable(make_ring):
    old = make_ring(("v1",))
    enc = encrypt_score(old, SECRET, **KW)
    both = KeyRing({"v1": old.get("v1"), "v2": os.urandom(32)}, "v2")   # 새 키로 교체, 옛 키 유지
    assert decrypt_score(both, enc, **KW) == SECRET
    assert encrypt_score(both, SECRET, **KW).key_version == "v2"


@pytest.mark.parametrize("field,value", [("child_id", "anon-test-002"),
                                         ("guardian_user_id", "22222222-2222-4222-8222-222222222222"),
                                         ("rule_version", "dev-1")])
def test_binding_to_row_context(make_ring, field, value):
    """다른 아동·다른 보호자·다른 규칙 버전 행으로 옮기면 복호화가 실패한다."""
    ring = make_ring()
    enc = encrypt_score(ring, SECRET, **KW)
    with pytest.raises(DecryptionError):
        decrypt_score(ring, enc, **{**KW, field: value})


def test_tampered_ciphertext_and_nonce_rejected(make_ring):
    ring = make_ring()
    enc = encrypt_score(ring, SECRET, **KW)
    flipped = bytes([enc.ciphertext[0] ^ 1]) + enc.ciphertext[1:]
    with pytest.raises(DecryptionError):
        decrypt_score(ring, dataclasses.replace(enc, ciphertext=flipped), **KW)
    with pytest.raises(DecryptionError):
        decrypt_score(ring, dataclasses.replace(enc, nonce=os.urandom(12)), **KW)


def test_key_version_label_tampering_rejected(make_ring):
    """key_version 표시만 바꾸면(같은 키가 두 버전에 있어도) AAD 불일치로 실패한다."""
    k = os.urandom(32)
    ring = KeyRing({"v1": k, "v2": k}, "v1")
    enc = encrypt_score(ring, SECRET, **KW)
    with pytest.raises(DecryptionError):
        decrypt_score(ring, dataclasses.replace(enc, key_version="v2"), **KW)


@pytest.mark.parametrize("bad", [True, None, "abc", float("nan"), float("inf")])
def test_invalid_score_values_rejected(make_ring, bad):
    with pytest.raises(ValueError):
        encrypt_score(make_ring(), bad, **KW)


def test_no_zero_substitution_in_result_model():
    assert PendingRule().compute(("voucher",)).score is None
    with pytest.raises(ValueError):
        ScoreResult(status="pending_rule", score=Decimal(0))        # 미산출에 0점 대체 금지
    with pytest.raises(ValueError):
        ScoreResult(status="computed")                              # 점수 없는 computed 금지
