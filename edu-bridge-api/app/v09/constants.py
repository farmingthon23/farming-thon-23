"""게임 한 판 전송 명세(게임별 측정 및 데이터 전송 명세 v0.2)에서 가져온 고정 표."""
from __future__ import annotations

# game_id -> (영역, 한 판의 본 문항 수 범위 {단계: 수} 대신 단계별 함수)
GAME_DOMAIN = {
    "seq_tap": "working_memory",
    "digit_back": "working_memory",
    "sign_search": "attention",
    "go_nogo": "attention",
    "pattern_pick": "reasoning",
    "rule_shift": "reasoning",
    "word_pic": "learning",
    "num_sense": "learning",
    "sound_same": "perception",
    "pic_match": "perception",
}

DOMAINS = {"working_memory", "attention", "reasoning", "learning", "perception"}
RESULTS = {"correct_first", "correct_after_hint", "correct_after_retry", "failed", "skipped", "timeout"}
STATUSES = {"completed", "abandoned"}
FORMS = {"A", "B", "C"}
MAX_LEVEL = 10

# 조기 종료(연속 2문항 실패)가 있는 게임
STOP_EARLY_GAMES = {"seq_tap", "digit_back"}


def expected_trials_for(game_id: str, level: int) -> int:
    """문항 은행(items.json)에서 확인한 한 판의 본 문항 수.

    ③ 8, ④ 15, ⑥ 1~3단계 10 / 4~10단계 12, 나머지 10.
    """
    if game_id == "sign_search":
        return 8
    if game_id == "go_nogo":
        return 15
    if game_id == "rule_shift":
        return 10 if level <= 3 else 12
    return 10


# 게임 한 판 기록에 붙으면 안 되는 키 (가입·피드·지원 관련, 개인정보)
# 비교는 소문자·밑줄 제거 형태로 한다 (supportTags == support_tags).
FORBIDDEN_KEYS_ANYWHERE = {
    "supporttags", "consentsigned", "nickname", "regioncode", "childgrade",
    "cards", "targeturl", "institutionname",
    "socialscore", "socialsecurityscore", "welfarescore", "supportscore",
    "birth", "birthdate", "birthyear", "phone", "email", "parentname",
}
# 최상위에서만 막는 키 (문항 extra 안의 일반 단어와 겹칠 수 있다).
# 주의: child_id 는 정상 항목이므로, 가입 요청의 camelCase 'childId' 만 원래 철자 그대로 비교한다.
FORBIDDEN_KEYS_TOP = {"mode", "name"}
FORBIDDEN_RAW_TOP = {"childId"}

# 가입 요청·피드 응답을 구분하는 표식
SIGNUP_KEYS = {"nickname", "regioncode", "childid", "childgrade", "supporttags", "consentsigned"}
FEED_KEYS = {"cards"}
