"""선택적 내부 분석 연결. 기존 공개 API는 변경하지 않는다."""
from step05.server_adapter import analyze_session as previous
from .strategies import infer

def analyze_session(session):
    return {**previous(session),'unsupervised_internal':infer(session)}
