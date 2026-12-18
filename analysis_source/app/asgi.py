"""uvicorn 이 부르는 진입점: uvicorn app.asgi:app

환경변수에서 설정을 읽어 앱을 만든다. (시험 코드는 이 파일을 가져오지 않고 create_app 을 직접 쓴다)
"""
from .main import create_app

app = create_app()
