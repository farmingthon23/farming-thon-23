"""16번 공통 예외. 메시지에는 키·점수·개인정보 값을 넣지 않는다."""


class EduApiError(Exception):
    """16번 모듈의 기본 예외."""


class NotAuthorizedError(EduApiError):
    """미인증이거나 연결되지 않은 아동에 접근 (존재 여부를 구분해 알려 주지 않는다)."""


class ValidationFailed(EduApiError):
    """입력 형식 오류. errors 에 필드 이름과 이유만 담는다."""

    def __init__(self, errors):
        super().__init__("; ".join(errors))
        self.errors = list(errors)


class KeyUnavailableError(EduApiError):
    """암호화 키가 없거나 해당 버전 키가 없음. 이때는 저장도 복호화도 하지 않는다."""


class DecryptionError(EduApiError):
    """변조·잘못된 키·다른 행의 암호문 등 복호화 실패."""


class ScoreNotAvailableError(EduApiError):
    """점수가 아직 계산되지 않음 (pending_rule 등). 0점으로 대체하지 않는다."""

    def __init__(self, status):
        super().__init__(f"score status={status}")
        self.status = status
