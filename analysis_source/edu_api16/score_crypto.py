"""점수 암호화 (AES-256-GCM).

· 기존 승인된 인증 암호화 함수/팀 키 관리 기능은 이 작업 폴더에서 찾지 못했다
  (edu-bridge-api 저장소 미포함). 그래서 검증된 라이브러리(cryptography)의 AES-GCM 을 쓰고,
  키는 서버 환경변수에서만 읽는다. 팀 기능이 확인되면 KeyRing 만 교체하면 된다.
· 키는 DB 행·브라우저·저장소·로그에 넣지 않는다. 이 파일은 키 값을 출력하지 않는다.
· AAD(추가 인증 데이터)에 child_id·guardian_user_id·key_version·rule_version 을 묶어,
  암호문을 다른 행으로 옮기거나 버전 표시를 바꾸면 복호화가 실패하게 한다.
"""
import base64
import binascii
import json
import os
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .errors import DecryptionError, KeyUnavailableError

ENV_KEYS = "EDU_SCORE_KEYS"            # 예: "v1:<base64 32바이트>,v2:<base64 32바이트>"
ENV_ACTIVE = "EDU_SCORE_ACTIVE_KEY"    # 새로 암호화할 때 쓸 키 버전 (예: "v2")
_AAD_PREFIX = b"edu-score-v1"


class KeyRing:
    """키 버전 → 32바이트 키. repr/str 에 키 값이 나오지 않는다."""

    def __init__(self, keys, active):
        if not keys or active not in keys:
            raise KeyUnavailableError("활성 키 버전을 찾을 수 없습니다")
        for ver, k in keys.items():
            if not isinstance(k, (bytes, bytearray)) or len(k) != 32:
                raise KeyUnavailableError(f"키 {ver} 형식 오류 (32바이트 필요)")
        self._keys = {str(v): bytes(k) for v, k in keys.items()}
        self.active = str(active)

    @classmethod
    def from_env(cls, environ=None):
        env = os.environ if environ is None else environ
        raw = env.get(ENV_KEYS, "").strip()
        active = env.get(ENV_ACTIVE, "").strip()
        if not raw or not active:
            raise KeyUnavailableError("암호화 키 환경변수가 설정되지 않았습니다")
        keys = {}
        for part in raw.split(","):
            ver, sep, b64 = part.strip().partition(":")
            if not sep or not ver:
                raise KeyUnavailableError("키 설정 형식 오류 (버전:base64)")
            try:
                keys[ver] = base64.b64decode(b64, validate=True)
            except (binascii.Error, ValueError):
                raise KeyUnavailableError(f"키 {ver} base64 형식 오류") from None
        return cls(keys, active)

    def get(self, version):
        try:
            return self._keys[version]
        except KeyError:
            raise KeyUnavailableError(f"키 버전 {version} 없음") from None

    def __repr__(self):
        return f"KeyRing(versions={sorted(self._keys)}, active={self.active!r})"

    __str__ = __repr__


@dataclass(frozen=True)
class EncryptedScore:
    ciphertext: bytes
    nonce: bytes
    key_version: str


def _aad(child_id, guardian_user_id, key_version, rule_version):
    return "|".join([_AAD_PREFIX.decode(), child_id, str(guardian_user_id), key_version, rule_version]).encode()


def _to_decimal(score):
    if isinstance(score, bool) or score is None:
        raise ValueError("점수 형식 오류")
    try:
        d = Decimal(str(score))
    except InvalidOperation:
        raise ValueError("점수 형식 오류") from None
    if not d.is_finite():
        raise ValueError("점수는 유한한 숫자여야 합니다")
    return d


def encrypt_score(ring, score, *, child_id, guardian_user_id, rule_version):
    """점수 하나를 암호화한다. 실패하면 예외 — 평문 반환·0점 대체 없음."""
    d = _to_decimal(score)
    if not rule_version:
        raise ValueError("rule_version 필요")
    ver = ring.active
    nonce = os.urandom(12)                       # GCM 96비트 nonce, 매번 새로 생성
    plain = json.dumps({"score": str(d)}).encode()
    ct = AESGCM(ring.get(ver)).encrypt(nonce, plain, _aad(child_id, guardian_user_id, ver, rule_version))
    return EncryptedScore(ct, nonce, ver)


def decrypt_score(ring, enc, *, child_id, guardian_user_id, rule_version):
    """복호화. 변조·잘못된 키·AAD 불일치는 DecryptionError, 키 버전 없음은 KeyUnavailableError."""
    key = ring.get(enc.key_version)
    try:
        plain = AESGCM(key).decrypt(
            enc.nonce, enc.ciphertext, _aad(child_id, guardian_user_id, enc.key_version, rule_version))
        return Decimal(json.loads(plain)["score"])
    except (InvalidTag, ValueError, KeyError, InvalidOperation):
        raise DecryptionError("점수를 복호화할 수 없습니다") from None
