# 게임 로그 샘플 (익명 테스트용)

게임이 실제로 만드는 JSON 그대로입니다. 아이 코드는 `anon-test-001~003`으로 바꿨습니다.

| 파일 | 내용 |
|---|---|
| `seq_tap_completed.session.json` | ① seq_tap, 레벨 3, 끝까지 함 (`status: completed`, 힌트 2번 사용, 클리어 실패) |
| `seq_tap_abandoned.session.json` | ① seq_tap, 레벨 4, 도중에 나감 (`status: abandoned`, 4문항만 기록) |
| `rule_shift_with_switches.session.json` | ⑥ rule_shift, 레벨 6, 규칙 전환 포함 (`extra.is_switch: true`인 문항, 전환 직후 오답 1건) |
| `*.events.json` | 같은 판에서 이벤트 버스로 나간 이벤트 전체 (`game_start`, `trial_start`, `hint`, `answer`, `trial_end`, `game_end`) |

- `*.session.json`이 `game_end` 이벤트의 `session`과 같은 내용이며, 서버로 보낼 최종 형태입니다.
- 필드 설명: `게임별 측정 및 데이터 전송 명세.md` 3장.
- **주의: 이 샘플은 사람이 아니라 자동 테스트 로봇이 플레이한 것입니다.** 형식 확인용이며, `rt_ms`(반응시간)와 `duration_ms`는 로봇이 시간을 빠르게 돌려서 실제 아이 값보다 훨씬 작습니다. 정답률과 오답 패턴도 실제 아이의 분포가 아닙니다.
- 분석 모델을 학습시키는 데는 쓰지 말고, 읽는 코드와 형식 검증에만 써 주세요.
