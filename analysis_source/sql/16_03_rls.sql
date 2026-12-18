-- =====================================================================
-- 16번: RLS + 권한 (서버 인가와 함께 쓰는 두 번째 방어선)
--   · 보호자: 연결된 자녀의 "허용 컬럼"만 조회. 쓰기 전부 불가.
--   · 아동 화면: 별도 인증이 정해지지 않아 보호자 로그인 세션을 그대로 쓴다고 가정 → 같은 최소 컬럼.
--   · 서버 전용(보호자·아동·미인증 접근 불가): 문항(정답열 포함), 분석 결과, 기준표,
--     충돌·보류, 암호화 점수, 저장 함수.
--   · service_role 은 RLS 우회가 기본이므로 "서비스 키로만 시험"한 것을 사용자 권한 통과로 보고하지 않는다.
-- =====================================================================
alter table eb_guardian_profiles      enable row level security;
alter table eb_child_links            enable row level security;
alter table eb_game_sessions          enable row level security;
alter table eb_game_trials            enable row level security;
alter table eb_session_conflicts      enable row level security;
alter table eb_child_progress_holds   enable row level security;
alter table eb_norm_table_versions    enable row level security;
alter table eb_analysis_results       enable row level security;
alter table eb_child_support_scores   enable row level security;

-- 기본 권한을 모두 회수한 뒤 필요한 것만 다시 준다
revoke all on eb_guardian_profiles, eb_child_links, eb_game_sessions, eb_game_trials,
              eb_session_conflicts, eb_child_progress_holds, eb_norm_table_versions,
              eb_analysis_results, eb_child_support_scores from anon, authenticated;
revoke all on function eb_ingest_game_session(jsonb, smallint, text) from public, anon, authenticated;
-- 저장 함수는 서버(service_role)만 실행한다
do $$ begin
  if exists (select 1 from pg_roles where rolname = 'service_role') then
    grant execute on function eb_ingest_game_session(jsonb, smallint, text) to service_role;
  end if;
end $$;

-- 보호자: 자기 프로필·자기 연결 조회
grant select on eb_guardian_profiles to authenticated;
create policy eb_profiles_self_select on eb_guardian_profiles
  for select to authenticated using (guardian_user_id = (select auth.uid()));

grant select on eb_child_links to authenticated;
create policy eb_links_self_select on eb_child_links
  for select to authenticated
  using (guardian_user_id = (select auth.uid()) and revoked_at is null);

-- 세션: 연결된 자녀의 판만, 허용 컬럼만 (level_result·summary·device·field_origin·해시는 제외)
grant select (session_id, child_id, grade, game_id, domain, level, form_id,
              session_no_overall, session_no_game, started_at, started_date_kst,
              status, finished, passed, next_level, expected_trials, played_trials)
  on eb_game_sessions to authenticated;
create policy eb_sessions_linked_select on eb_game_sessions
  for select to authenticated
  using (exists (select 1 from eb_child_links l
                  where l.child_id = eb_game_sessions.child_id
                    and l.guardian_user_id = (select auth.uid())
                    and l.revoked_at is null));

-- 문항·분석·기준표·충돌·보류·점수: authenticated/anon 정책을 만들지 않음 (= 전부 거부)
-- (RLS 켜짐 + 권한 회수 + 정책 없음)
