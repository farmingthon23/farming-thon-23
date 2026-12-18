-- 승인된 별도 개발 프로젝트 전용. 자동 실행하지 않는다.
create table public.bridge09 (
 owner uuid primary key references auth.users(id) on delete cascade,
 child text unique not null check(child ~ '^[A-Za-z0-9_-]{1,64}$' and child <> 'demo-child'),
 grade smallint not null check(grade between 1 and 3),
 revision bigint not null default 0, payload text
);
alter table public.bridge09 enable row level security;
revoke all on public.bridge09 from anon, authenticated;
grant select on public.bridge09 to authenticated;
grant select,insert,update(payload,revision) on public.bridge09 to service_role;
create policy own09 on public.bridge09 for select to authenticated using (auth.uid()=owner);
-- 관리자가 검증한 보호자 UUID, 익명 자녀 코드, 학년만 별도 등록한다. 한 계정에 자녀 한 명.
