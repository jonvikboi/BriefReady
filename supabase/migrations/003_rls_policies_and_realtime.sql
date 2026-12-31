-- BriefReady Row-Level Security (RLS) policies, least-privilege grants,
-- and Supabase Realtime broadcast/publication configuration (003).
-- Contributor: Joshua Jose (Team 141 coders, CHRIST University)

begin;

-- ============================================================================
-- 1. AUTH CONTEXT & PROJECT ACCESS HELPERS
-- ============================================================================
create or replace function public.current_user_email()
returns text
language plpgsql
stable
security definer
set search_path = ''
as $$
declare
  jwt_email text;
begin
  begin
    execute 'select lower(coalesce(auth.jwt()->>''email'', ''''))' into jwt_email;
  exception
    when invalid_schema_name or undefined_function then
      jwt_email := lower(coalesce(current_setting('request.jwt.claim.email', true), ''));
  end;
  return coalesce(jwt_email, '');
end;
$$;

create or replace function public.has_project_role(p_project_id text, p_roles text[])
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1
    from public.project_members pm
    where pm.project_id = p_project_id
      and lower(pm.email) = public.current_user_email()
      and pm.role = any(p_roles)
  )
  or exists (
    select 1
    from public.projects pr
    where pr.id = p_project_id
      and lower(pr.owner) = public.current_user_email()
      and 'owner' = any(p_roles)
  );
$$;

-- ============================================================================
-- 2. ENABLE RLS ACROSS ALL NORMALIZED TABLES
-- ============================================================================
alter table public.project_members enable row level security;
alter table public.source_messages enable row level security;
alter table public.project_analyses enable row level security;
alter table public.requirements enable row level security;
alter table public.requirement_evidence enable row level security;
alter table public.requirement_dependencies enable row level security;
alter table public.review_sessions enable row level security;
alter table public.review_cards enable row level security;
alter table public.feature_estimates enable row level security;
alter table public.client_decisions enable row level security;
alter table public.project_conflicts enable row level security;
alter table public.discussions enable row level security;
alter table public.discussion_messages enable row level security;
alter table public.meeting_proposals enable row level security;
alter table public.brief_versions enable row level security;
alter table public.scope_change_requests enable row level security;
alter table public.activity_logs enable row level security;
alter table public.idempotency_keys enable row level security;

-- ============================================================================
-- 3. LEAST-PRIVILEGE GRANTS (anon locked out; authenticated scoped via RLS)
-- ============================================================================
do $$
begin
  -- Revoke everything from PUBLIC and anon so unauthenticated browsers cannot query tables directly.
  revoke all on
    public.project_members,
    public.source_messages,
    public.project_analyses,
    public.requirements,
    public.requirement_evidence,
    public.requirement_dependencies,
    public.review_sessions,
    public.review_cards,
    public.feature_estimates,
    public.client_decisions,
    public.project_conflicts,
    public.discussions,
    public.discussion_messages,
    public.meeting_proposals,
    public.brief_versions,
    public.scope_change_requests,
    public.activity_logs,
    public.idempotency_keys
  from public;

  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on
      public.profiles,
      public.sessions,
      public.projects,
      public.links,
      public.guests,
      public.memberships,
      public.project_members,
      public.source_messages,
      public.project_analyses,
      public.requirements,
      public.requirement_evidence,
      public.requirement_dependencies,
      public.review_sessions,
      public.review_cards,
      public.feature_estimates,
      public.client_decisions,
      public.project_conflicts,
      public.discussions,
      public.discussion_messages,
      public.meeting_proposals,
      public.brief_versions,
      public.scope_change_requests,
      public.activity_logs,
      public.idempotency_keys
    from anon;
  end if;

  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    -- Never expose local credential hash/salt/recovery columns or raw token hashes to authenticated role.
    grant select (id, email, full_name, organization, role, timezone, default_currency, bio, created_at, updated_at),
          update (full_name, organization, timezone, default_currency, bio)
      on public.profiles to authenticated;

    grant select, insert, update, delete on
      public.projects,
      public.project_members,
      public.requirements,
      public.requirement_evidence,
      public.requirement_dependencies,
      public.review_cards,
      public.feature_estimates,
      public.discussions,
      public.discussion_messages,
      public.meeting_proposals,
      public.scope_change_requests
    to authenticated;

    grant select, insert on
      public.source_messages,
      public.project_analyses,
      public.client_decisions,
      public.project_conflicts,
      public.brief_versions,
      public.activity_logs,
      public.idempotency_keys
    to authenticated;

    grant select (id, project_id, status, stale_reason, selected_card_keys, snapshot_currency, snapshot_budget_minor, snapshot_base_minor, is_delta_review, expires_at, submitted_at, revoked_at, created_by, created_at, updated_at)
      on public.review_sessions to authenticated;

    grant execute on function public.current_user_email() to authenticated;
    grant execute on function public.has_project_role(text, text[]) to authenticated;
  end if;
end $$;

-- ============================================================================
-- 4. ROW-LEVEL SECURITY POLICIES
-- ============================================================================

-- Profiles: users only access their own profile row
drop policy if exists profiles_select_own on public.profiles;
create policy profiles_select_own on public.profiles
  for select using (lower(email) = public.current_user_email());

drop policy if exists profiles_update_own on public.profiles;
create policy profiles_update_own on public.profiles
  for update using (lower(email) = public.current_user_email())
  with check (lower(email) = public.current_user_email());

-- Projects: members can read, owners/editors can update, only owner can delete
drop policy if exists projects_select_member on public.projects;
create policy projects_select_member on public.projects
  for select using (public.has_project_role(id, array['owner', 'editor', 'viewer']));

drop policy if exists projects_insert_owner on public.projects;
create policy projects_insert_owner on public.projects
  for insert with check (lower(owner) = public.current_user_email());

drop policy if exists projects_update_editor on public.projects;
create policy projects_update_editor on public.projects
  for update using (public.has_project_role(id, array['owner', 'editor']))
  with check (public.has_project_role(id, array['owner', 'editor']));

drop policy if exists projects_delete_owner on public.projects;
create policy projects_delete_owner on public.projects
  for delete using (public.has_project_role(id, array['owner']));

-- Project members: project members can inspect roster; only owner manages membership
drop policy if exists project_members_select on public.project_members;
create policy project_members_select on public.project_members
  for select using (public.has_project_role(project_id, array['owner', 'editor', 'viewer']));

drop policy if exists project_members_manage_owner on public.project_members;
create policy project_members_manage_owner on public.project_members
  for all using (public.has_project_role(project_id, array['owner']))
  with check (public.has_project_role(project_id, array['owner']));

-- Source messages: read for members, append-only insert for owner/editor, never updated
drop policy if exists source_messages_select on public.source_messages;
create policy source_messages_select on public.source_messages
  for select using (public.has_project_role(project_id, array['owner', 'editor', 'viewer']));

drop policy if exists source_messages_insert on public.source_messages;
create policy source_messages_insert on public.source_messages
  for insert with check (public.has_project_role(project_id, array['owner', 'editor']));

-- Helper block to apply standard member-read / editor-write RLS policies to child tables
do $$
declare
  tbl text;
  read_write_tables text[] := array[
    'requirements',
    'requirement_evidence',
    'requirement_dependencies',
    'review_cards',
    'feature_estimates',
    'discussions',
    'discussion_messages',
    'meeting_proposals',
    'scope_change_requests'
  ];
  append_only_tables text[] := array[
    'project_analyses',
    'review_sessions',
    'client_decisions',
    'project_conflicts',
    'brief_versions',
    'activity_logs',
    'idempotency_keys'
  ];
begin
  foreach tbl in array read_write_tables loop
    execute format('drop policy if exists %I_select on public.%I', tbl, tbl);
    execute format(
      'create policy %I_select on public.%I for select using (public.has_project_role(project_id, array[''owner'',''editor'',''viewer'']))',
      tbl, tbl
    );
    execute format('drop policy if exists %I_write on public.%I', tbl, tbl);
    execute format(
      'create policy %I_write on public.%I for all using (public.has_project_role(project_id, array[''owner'',''editor''])) with check (public.has_project_role(project_id, array[''owner'',''editor'']))',
      tbl, tbl
    );
  end loop;

  foreach tbl in array append_only_tables loop
    execute format('drop policy if exists %I_select on public.%I', tbl, tbl);
    execute format(
      'create policy %I_select on public.%I for select using (public.has_project_role(project_id, array[''owner'',''editor'',''viewer'']))',
      tbl, tbl
    );
    execute format('drop policy if exists %I_insert on public.%I', tbl, tbl);
    execute format(
      'create policy %I_insert on public.%I for insert with check (public.has_project_role(project_id, array[''owner'',''editor'']))',
      tbl, tbl
    );
  end loop;
end $$;

-- ============================================================================
-- 5. UPGRADED REALTIME & MEMBERSHIP TRIGGER (safe on Supabase & vanilla PG)
-- ============================================================================
create or replace function public.project_activity()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  if tg_op = 'INSERT' then
    insert into public.memberships(project, email, permission)
      values (new.id, lower(new.owner), 'owner')
      on conflict (project, email) do nothing;
    insert into public.project_members(project_id, email, role, invited_by)
      values (new.id, lower(new.owner), 'owner', lower(new.owner))
      on conflict (project_id, email) do nothing;
  else
    if new.rev <> old.rev + 1 or new.owner <> old.owner then
      raise exception 'Invalid project update';
    end if;
    -- Refresh-only broadcast on project channel: zero client data, prices, or notes leaked.
    begin
      perform realtime.send(
        jsonb_build_object('rev', new.rev, 'updated', new.updated),
        'refresh',
        'brief-' || new.id,
        false
      );
    exception
      when invalid_schema_name or undefined_function then
        null;
    end;
  end if;
  return new;
end;
$$;

revoke all on function public.project_activity() from public;
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on function public.project_activity() from anon;
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    revoke all on function public.project_activity() from authenticated;
  end if;
end $$;

-- Add normalized collaboration tables to supabase_realtime publication when present
do $$
declare
  tbl text;
  rt_tables text[] := array[
    'projects',
    'client_decisions',
    'discussions',
    'discussion_messages',
    'meeting_proposals',
    'brief_versions',
    'activity_logs'
  ];
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
    foreach tbl in array rt_tables loop
      if not exists (
        select 1
        from pg_publication_tables
        where pubname = 'supabase_realtime'
          and schemaname = 'public'
          and tablename = tbl
      ) then
        execute format('alter publication supabase_realtime add table public.%I', tbl);
      end if;
    end loop;
  end if;
end $$;

commit;
