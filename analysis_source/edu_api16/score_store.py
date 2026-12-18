"""점수 저장·조회 (산식과 분리).

· save_score  : 서버 내부에서 암호화한 뒤 DB 에 넣는다. 키가 없거나 암호화 실패 시 아무것도 저장하지 않는다.
· read_score_internal : 권한 확인(연결된 보호자 본인) 후 서버 내부에서만 복호화한다.
  반환값(평문 점수)은 서버 내부 계산용이며, 공개 응답·로그·카드 태그에 넣지 않는다.
conn 은 psycopg 3 연결이다. 트랜잭션 경계는 호출하는 쪽이 정한다.
"""
from .errors import NotAuthorizedError, ScoreNotAvailableError
from .score_crypto import EncryptedScore, decrypt_score, encrypt_score
from .score_rules import ScoreResult


def save_score(conn, ring, *, guardian_user_id, child_id, result: ScoreResult):
    """점수(또는 미산출 상태)를 저장한다. 평문 점수는 DB 에 들어가지 않는다."""
    if result.status == "computed":
        # 암호화가 실패하면 여기서 예외가 나고 INSERT 는 실행되지 않는다.
        enc = encrypt_score(ring, result.score, child_id=child_id,
                            guardian_user_id=guardian_user_id, rule_version=result.rule_version)
        conn.execute(
            """insert into eb_child_support_scores
                 (child_id, guardian_user_id, status, score_ct, score_nonce, key_version, rule_version, computed_at)
               values (%s, %s, 'computed', %s, %s, %s, %s, now())
               on conflict (child_id) do update set
                 guardian_user_id = excluded.guardian_user_id, status = 'computed',
                 score_ct = excluded.score_ct, score_nonce = excluded.score_nonce,
                 key_version = excluded.key_version, rule_version = excluded.rule_version,
                 computed_at = now(), updated_at = now()""",
            (child_id, guardian_user_id, enc.ciphertext, enc.nonce, enc.key_version, result.rule_version))
    else:
        # 미산출·부족·오류: 암호문을 비우고 상태만 남긴다 (0점 대체 없음)
        conn.execute(
            """insert into eb_child_support_scores
                 (child_id, guardian_user_id, status, rule_version)
               values (%s, %s, %s, %s)
               on conflict (child_id) do update set
                 guardian_user_id = excluded.guardian_user_id, status = excluded.status,
                 score_ct = null, score_nonce = null, key_version = null,
                 rule_version = excluded.rule_version, computed_at = null, updated_at = now()""",
            (child_id, guardian_user_id, result.status, result.rule_version))


def read_score_internal(conn, ring, *, requester_user_id, child_id):
    """권한 확인 → 복호화. 평문 점수를 돌려주므로 서버 내부 전용으로만 호출한다."""
    if not requester_user_id:
        raise NotAuthorizedError("인증이 필요합니다")
    row = conn.execute(
        """select s.status, s.score_ct, s.score_nonce, s.key_version, s.rule_version, s.guardian_user_id
             from eb_child_support_scores s
             join eb_child_links l on l.child_id = s.child_id and l.revoked_at is null
            where s.child_id = %s and l.guardian_user_id = %s and s.guardian_user_id = %s""",
        (child_id, requester_user_id, requester_user_id)).fetchone()
    if row is None:
        raise NotAuthorizedError("접근할 수 없습니다")   # 없는 아동과 타인 아동을 구분해 알려 주지 않는다
    status, ct, nonce, key_version, rule_version, owner = row
    if status != "computed":
        raise ScoreNotAvailableError(status)
    return decrypt_score(ring, EncryptedScore(bytes(ct), bytes(nonce), key_version),
                         child_id=child_id, guardian_user_id=owner, rule_version=rule_version)
