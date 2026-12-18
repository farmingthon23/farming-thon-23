-- =====================================================================
-- 16번 복구(롤백) 스크립트: 16번이 만든 eb_ 신규 객체만 지운다.
-- 기존 운영 테이블은 건드리지 않는다. 로컬/개발 DB 전용. 실행 전 DB 이름을 꼭 확인할 것.
-- =====================================================================
drop function if exists eb_ingest_game_session(jsonb, smallint, text);
drop table if exists eb_child_support_scores;
drop table if exists eb_analysis_results;
drop table if exists eb_norm_table_versions;
drop table if exists eb_child_progress_holds;
drop table if exists eb_session_conflicts;
drop table if exists eb_game_trials;
drop table if exists eb_game_sessions;
drop table if exists eb_child_links;
drop table if exists eb_guardian_profiles;
