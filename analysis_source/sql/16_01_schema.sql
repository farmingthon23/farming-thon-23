-- =====================================================================
-- 16번: 새 판(게임 한 판 = 한 게임의 한 단계) 구조 저장 스키마
-- 원칙
--   · 신규 테이블만 만든다 (이름 앞에 eb_ 를 붙여 기존 운영 테이블과 겹치지 않게 함).
--   · 기존 테이블을 DROP / TRUNCATE / ALTER 하지 않는다.
--   · 로컬 또는 전용 개발 DB에서만 실행한다. (운영 DB 적용은 팀 합의 후)
-- 구분: 아동·보호자 연결 / 게임 세션 / 문항 / 분석 결과 / 버전별 기준표 / 점수(암호화)
-- =====================================================================

-- ---------- 1. 보호자 프로필 (가입 요청: nickname, regionCode, consentSigned) ----------
create table if not exists eb_guardian_profiles (
  guardian_user_id uuid primary key,                      -- Supabase auth.users.id (로그인한 보호자)
  nickname         text not null check (char_length(nickname) between 1 and 20),
  region_code      text not null check (region_code ~ '^[a-z]+(-[a-z0-9]+)*$'),
  consent_signed   boolean not null check (consent_signed),   -- 가입 동의: false 이면 저장하지 않는다
  consent_at       timestamptz not null default now(),
  consent_version  text,                                   -- 동의서 버전 (15번 문서와 맞출 자리)
  shortform_opt_in boolean not null default false,         -- 전문 평가 후 숏폼 수신 선택: 가입 동의와 따로 관리
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now()
);

-- ---------- 2. 아동·보호자 연결 (childId, childGrade) ----------
-- 게임 JSON 의 child_id / grade 와 이 표를 연결한다. 게임이 보낸 grade 는 null 일 수 있으므로
-- 서버가 확인한 이 표의 grade 를 기준으로 쓴다.
create table if not exists eb_child_links (
  child_id         text primary key check (child_id ~ '^[A-Za-z0-9_-]{3,64}$'),  -- 익명 코드만. 이름·연락처 금지
  guardian_user_id uuid not null references eb_guardian_profiles(guardian_user_id),
  grade            smallint not null check (grade between 1 and 3),
  linked_at        timestamptz not null default now(),
  revoked_at       timestamptz                                                   -- 연결 해제 시 시각 (행은 지우지 않음)
);
create index if not exists eb_child_links_guardian_idx on eb_child_links(guardian_user_id);

-- ---------- 3. 게임 세션 (한 판) ----------
create table if not exists eb_game_sessions (
  session_id          uuid primary key,                    -- 판 ID (게임이 만든 UUID)
  child_id            text not null references eb_child_links(child_id),
  grade               smallint not null check (grade between 1 and 3),  -- 서버가 확인한 학년
  grade_game_raw      smallint,                            -- 게임이 보낸 원래 grade (null 가능). 출처 보존
  schema_version      text not null,
  game_id             text not null check (game_id in
                        ('seq_tap','digit_back','sign_search','go_nogo','pattern_pick',
                         'rule_shift','word_pic','num_sense','sound_same','pic_match')),
  domain              text not null check (domain in
                        ('working_memory','attention','reasoning','learning','perception')),
  level               smallint not null check (level between 1 and 10),   -- 이번 판의 단계
  form_id             text not null check (form_id in ('A','B','C')),
  session_no_overall  integer  not null check (session_no_overall >= 1),  -- 실행 번호 1: 전체 기준
  session_no_game     integer  not null check (session_no_game >= 1),     -- 실행 번호 2: 게임별 기준
  -- 시작 시각: 원문, UTC 시각, 원문의 시간대 오프셋(분), 한국 날짜(서버 계산)
  started_at_raw      text not null,
  started_at          timestamptz not null,
  started_tz_offset_min integer not null,
  started_date_kst    date generated always as ((started_at at time zone 'Asia/Seoul')::date) stored,
  duration_ms         integer check (duration_ms is null or duration_ms >= 0),
  -- 완료 상태: status_raw 는 받은 그대로, status 는 정규화 값
  status_raw          text not null,
  status              text not null check (status in ('completed','abandoned','unknown')),
  stopped_early       boolean not null default false,      -- ①② 연속 2문항 실패 조기 종료
  motor_baseline_ms   integer,
  device              jsonb,
  app_version         text,
  -- 클리어 판정 (level_result 에서 꺼낸 값 + 원본)
  expected_trials     integer,
  played_trials       integer,
  finished            boolean,
  hint_used           boolean,
  first_try_acc       numeric(5,4),
  passed              boolean,
  next_level          smallint,
  level_result        jsonb not null,                      -- 원본 보존
  summary             jsonb not null,                      -- 기준선·추가 지표(게임별 요약) 원본 보존
  field_origin        jsonb not null default '{}'::jsonb,  -- 필드 출처 (game / link / server)
  payload_sha256      text not null,                       -- 같은 판 재전송 판별용
  progress_hold       boolean not null default false,      -- 실행 번호 충돌 → 진행 지표만 보류
  received_at         timestamptz not null default now()
);
create index if not exists eb_game_sessions_child_game_idx
  on eb_game_sessions(child_id, game_id, session_no_game);   -- 일부러 UNIQUE 아님: 충돌 판을 지우지 않기 위해
create index if not exists eb_game_sessions_child_overall_idx
  on eb_game_sessions(child_id, session_no_overall);

-- ---------- 4. 문항 ----------
-- 키는 (판 ID, trial_no). item_id 는 키로 쓰지 않는다.
-- 실제 규격: trial_no 는 연습 문항부터 이어 세고, 연습·본 문항 item_id 는 겹치지 않음(샘플·문항은행 확인).
-- 그래도 item_id 가 다른 판·다른 폼에서 반복되므로 판 안의 키는 trial_no 로 한다.
create table if not exists eb_game_trials (
  session_id          uuid not null references eb_game_sessions(session_id) on delete cascade,
  trial_no            integer not null check (trial_no >= 1),
  item_id             text not null,
  is_practice         boolean not null,
  level               smallint not null check (level between 1 and 10),
  load                numeric,
  load_unit           text,
  presented_at_ms     integer,
  input_enabled_at_ms integer,
  rt_ms               integer,
  is_correct_first    boolean,
  result              text not null check (result in
                        ('correct_first','correct_after_hint','correct_after_retry','failed','skipped','timeout')),
  wrong_count         integer not null default 0 check (wrong_count >= 0),
  hint_count          integer not null default 0 check (hint_count >= 0),
  hint_level_max      smallint not null default 0 check (hint_level_max between 0 and 3),
  retry_count         integer not null default 0 check (retry_count >= 0),
  rt_after_help_ms    integer,
  error_type          text[] not null default '{}',
  extra               jsonb not null default '{}'::jsonb,  -- 게임별 추가 데이터. 정답열(target_*) 포함 → 보호자 공개 금지
  primary key (session_id, trial_no)
);

-- ---------- 5. 실행 번호 충돌 추적 / 진행 지표 보류 ----------
create table if not exists eb_session_conflicts (
  conflict_id   bigserial primary key,
  kind          text not null check (kind in
                  ('dup_session_no_game','dup_session_no_overall','session_id_payload_mismatch')),
  child_id      text not null,
  game_id       text,
  session_ids   uuid[] not null,
  detail        jsonb not null default '{}'::jsonb,
  detected_at   timestamptz not null default now(),
  resolved_at   timestamptz
);
create table if not exists eb_child_progress_holds (
  child_id   text not null,
  game_id    text not null default '*',     -- '*' = 게임 전체(전체 실행 번호 충돌)
  reason     text not null,
  opened_at  timestamptz not null default now(),
  resolved_at timestamptz,
  primary key (child_id, game_id, reason)
);

-- ---------- 6. 분석 결과 / 버전별 기준표 (서버 전용. 공개 경로 없음) ----------
create table if not exists eb_norm_table_versions (
  norm_version text not null,
  game_id      text not null,
  grade        smallint not null check (grade between 1 and 3),
  level        smallint not null check (level between 1 and 10),
  payload      jsonb not null,
  status       text not null default 'draft' check (status in ('draft','approved','retired')),
  created_at   timestamptz not null default now(),
  primary key (norm_version, game_id, grade, level)
);
create table if not exists eb_analysis_results (
  analysis_id      bigserial primary key,
  session_id       uuid not null references eb_game_sessions(session_id) on delete cascade,
  analyzer_version text not null,
  norm_version     text,                      -- 비교값이 없으면 null → 해당 축은 미확인
  result           jsonb not null,            -- 모델 내부 점수 포함 가능 → 공개 경로 금지
  created_at       timestamptz not null default now()
);

-- ---------- 7. 사회보장 점수 (암호문만 저장) ----------
-- supportTags 원본은 저장하지 않는다. 점수만 서버에서 암호화해 넣는다.
-- computed 가 아니면 암호문·nonce 는 null (0점 대체 금지).
create table if not exists eb_child_support_scores (
  child_id         text primary key references eb_child_links(child_id),
  guardian_user_id uuid not null references eb_guardian_profiles(guardian_user_id),
  status           text not null check (status in ('computed','pending_rule','insufficient_input','error')),
  score_ct         bytea,
  score_nonce      bytea,
  key_version      text,
  rule_version     text,
  computed_at      timestamptz,
  updated_at       timestamptz not null default now(),
  constraint eb_scores_shape check (
    (status = 'computed' and score_ct is not null and score_nonce is not null
       and key_version is not null and rule_version is not null)
    or (status <> 'computed' and score_ct is null and score_nonce is null)
  )
);
