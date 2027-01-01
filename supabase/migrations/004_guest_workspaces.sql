-- BriefReady guest workspaces & safe guest-to-registered ownership transfer (004).
-- Allows first-time developers to persist drafts, share client review links,
-- receive live updates, and optionally convert their guest workspace into a
-- registered account without losing data.

begin;

create table if not exists public.guest_workspaces (
  id text primary key,
  owner_key text unique not null,
  expires bigint not null,
  claimed_by text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_guest_workspaces_expires
  on public.guest_workspaces(expires);

alter table public.guest_workspaces enable row level security;

revoke all on public.guest_workspaces from public;
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on public.guest_workspaces from anon;
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    revoke all on public.guest_workspaces from authenticated;
  end if;
end $$;

alter table public.projects
  add column if not exists is_guest boolean not null default false,
  add column if not exists guest_expires_at timestamptz;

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
    if new.rev <> old.rev + 1 or (
      new.owner <> old.owner
      and not (old.owner like 'guest:%' and new.owner not like 'guest:%')
    ) then
      raise exception 'Invalid project update';
    end if;
    if new.owner <> old.owner then
      delete from public.memberships where project = new.id and email = old.owner;
      insert into public.memberships(project, email, permission)
        values (new.id, lower(new.owner), 'owner')
        on conflict (project, email) do update set permission = 'owner';
      delete from public.project_members where project_id = new.id and lower(email) = lower(old.owner);
      insert into public.project_members(project_id, email, role, invited_by)
        values (new.id, lower(new.owner), 'owner', lower(new.owner))
        on conflict (project_id, email) do update set role = 'owner';
    end if;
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

commit;
