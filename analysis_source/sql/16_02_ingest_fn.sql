-- =====================================================================
-- 16번: 한 판 원자적 저장 함수
--   · 한 번의 호출 = 한 트랜잭션. 중간에 실패하면 세션·문항 모두 롤백된다.
--   · 같은 판(session_id)을 동시에 보내도 advisory lock 으로 직렬화되어 한 판만 남는다.
--   · 실행 번호가 겹치는 다른 판은 삭제하지 않고 충돌 기록 + 진행 지표 보류만 한다.
--   · 서버(service_role) 전용. 보호자·아동·미인증은 EXECUTE 불가 (16_03_rls.sql 에서 회수).
-- =====================================================================
create or replace function eb_ingest_game_session(
  p            jsonb,      -- 게임이 보낸 세션 JSON 전체 (명세 3장)
  p_grade      smallint,   -- 서버가 보호자-아동 연결에서 확인한 학년
  p_sha        text        -- 서버가 계산한 payload SHA-256
) returns jsonb
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
  v_sid       uuid := (p->>'session_id')::uuid;
  v_child     text := p->>'child_id';
  v_game      text := p->>'game_id';
  v_raw_ts    text := p->>'started_at';
  v_offset    integer;
  v_status    text := p->>'status';
  v_old_sha   text;
  v_conf_ids  uuid[];
  v_lr        jsonb := p->'level_result';
  t           jsonb;
  v_hold      boolean := false;
begin
  -- 같은 아동의 저장은 한 줄로 세운다 (실행 번호 충돌 검사의 경쟁 상태 방지)
  perform pg_advisory_xact_lock(hashtextextended('eb_child:' || v_child, 0));
  perform pg_advisory_xact_lock(hashtextextended('eb_session:' || v_sid::text, 0));

  -- 이미 있는 판이면: 내용이 같으면 중복, 다르면 충돌로만 기록하고 덮어쓰지 않는다
  select payload_sha256 into v_old_sha from eb_game_sessions where session_id = v_sid;
  if found then
    if v_old_sha = p_sha then
      return jsonb_build_object('result', 'duplicate', 'session_id', v_sid);
    end if;
    insert into eb_session_conflicts(kind, child_id, game_id, session_ids, detail)
    values ('session_id_payload_mismatch', v_child, v_game, array[v_sid],
            jsonb_build_object('old_sha', v_old_sha, 'new_sha', p_sha));
    return jsonb_build_object('result', 'conflict_payload_mismatch', 'session_id', v_sid);
  end if;

  -- 시작 시각의 시간대 오프셋(분): 'Z' 는 0, '+09:00' 은 540
  if v_raw_ts ~ 'Z$' then
    v_offset := 0;
  elsif v_raw_ts ~ '[+-][0-9]{2}:?[0-9]{2}$' then
    v_offset := (case when substring(v_raw_ts from '([+-])[0-9]{2}:?[0-9]{2}$') = '-' then -1 else 1 end)
      * ( substring(v_raw_ts from '[+-]([0-9]{2}):?[0-9]{2}$')::int * 60
        + substring(v_raw_ts from '[+-][0-9]{2}:?([0-9]{2})$')::int );
  else
    raise exception 'started_at 에 시간대가 없습니다' using errcode = '22023';
  end if;

  insert into eb_game_sessions(
    session_id, child_id, grade, grade_game_raw, schema_version, game_id, domain, level, form_id,
    session_no_overall, session_no_game,
    started_at_raw, started_at, started_tz_offset_min,
    duration_ms, status_raw, status, stopped_early, motor_baseline_ms, device, app_version,
    expected_trials, played_trials, finished, hint_used, first_try_acc, passed, next_level,
    level_result, summary, field_origin, payload_sha256)
  values (
    v_sid, v_child, p_grade, nullif(p->>'grade','')::smallint, p->>'schema_version', v_game,
    p->>'domain', (p->>'level')::smallint, p->>'form_id',
    (p->>'session_no_overall')::int, (p->>'session_no_game')::int,
    v_raw_ts, v_raw_ts::timestamptz, v_offset,
    nullif(p->>'duration_ms','')::int, v_status,
    case when v_status in ('completed','abandoned') then v_status else 'unknown' end,
    coalesce((p->>'stopped_early')::boolean, false),
    nullif(p->>'motor_baseline_ms','')::int, p->'device', p->>'app_version',
    nullif(v_lr->>'expected_trials','')::int, nullif(v_lr->>'played_trials','')::int,
    (v_lr->>'finished')::boolean, (v_lr->>'hint_used')::boolean,
    nullif(v_lr->>'first_try_acc','')::numeric, (v_lr->>'passed')::boolean,
    nullif(v_lr->>'next_level','')::smallint,
    v_lr, coalesce(p->'summary', '{}'::jsonb),
    jsonb_build_object(
      'grade', case when p->>'grade' is null then 'link' else 'link(game_reported_kept_in_grade_game_raw)' end,
      'status', 'game', 'level_result', 'game', 'summary', 'game',
      'started_date_kst', 'server_generated', 'progress_hold', 'server'),
    p_sha);

  -- 문항: 키는 (session_id, trial_no)
  for t in select * from jsonb_array_elements(coalesce(p->'trials', '[]'::jsonb)) loop
    insert into eb_game_trials(
      session_id, trial_no, item_id, is_practice, level, load, load_unit,
      presented_at_ms, input_enabled_at_ms, rt_ms, is_correct_first, result,
      wrong_count, hint_count, hint_level_max, retry_count, rt_after_help_ms, error_type, extra)
    values (
      v_sid, (t->>'trial_no')::int, t->>'item_id', (t->>'is_practice')::boolean,
      (t->>'level')::smallint, nullif(t->>'load','')::numeric, t->>'load_unit',
      nullif(t->>'presented_at_ms','')::int, nullif(t->>'input_enabled_at_ms','')::int,
      nullif(t->>'rt_ms','')::int, (t->>'is_correct_first')::boolean, t->>'result',
      coalesce((t->>'wrong_count')::int, 0), coalesce((t->>'hint_count')::int, 0),
      coalesce((t->>'hint_level_max')::smallint, 0), coalesce((t->>'retry_count')::int, 0),
      nullif(t->>'rt_after_help_ms','')::int,
      coalesce(array(select jsonb_array_elements_text(t->'error_type')), '{}'),
      coalesce(t->'extra', '{}'::jsonb));
  end loop;

  -- 실행 번호 충돌: 지우지 않고 추적 + 진행 지표만 보류
  select array_agg(session_id) into v_conf_ids from eb_game_sessions
   where child_id = v_child and game_id = v_game
     and session_no_game = (p->>'session_no_game')::int and session_id <> v_sid;
  if v_conf_ids is not null then
    insert into eb_session_conflicts(kind, child_id, game_id, session_ids, detail)
    values ('dup_session_no_game', v_child, v_game, v_conf_ids || v_sid,
            jsonb_build_object('session_no_game', (p->>'session_no_game')::int));
    insert into eb_child_progress_holds(child_id, game_id, reason)
    values (v_child, v_game, 'dup_session_no_game') on conflict do nothing;
    update eb_game_sessions set progress_hold = true
     where session_id = any(v_conf_ids || v_sid);
    v_hold := true;
  end if;

  v_conf_ids := null;
  select array_agg(session_id) into v_conf_ids from eb_game_sessions
   where child_id = v_child and session_no_overall = (p->>'session_no_overall')::int
     and session_id <> v_sid;
  if v_conf_ids is not null then
    insert into eb_session_conflicts(kind, child_id, game_id, session_ids, detail)
    values ('dup_session_no_overall', v_child, null, v_conf_ids || v_sid,
            jsonb_build_object('session_no_overall', (p->>'session_no_overall')::int));
    insert into eb_child_progress_holds(child_id, game_id, reason)
    values (v_child, '*', 'dup_session_no_overall') on conflict do nothing;
    update eb_game_sessions set progress_hold = true
     where session_id = any(v_conf_ids || v_sid);
    v_hold := true;
  end if;

  return jsonb_build_object('result', 'inserted', 'session_id', v_sid, 'progress_hold', v_hold);
end;
$$;
