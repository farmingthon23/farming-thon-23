import json
from pathlib import Path

def load(path):
    # 개발용 익명 이벤트 배열만 읽는다.
    data = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if not isinstance(data, list):
        raise ValueError('JSON 배열이 필요합니다')
    return data
