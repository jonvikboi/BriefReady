-- Only the backend database connection can access these tables.
begin;
create table public.profiles(email text primary key,salt text,hash text,recovery text);
create table public.sessions(id text primary key,email text not null,expires bigint not null);
create table public.projects(id text primary key,owner text not null,body text not null,rev integer not null check(rev>=0),updated text not null,check(body::jsonb->>'id'=id));
create table public.links(id text primary key,project text unique not null references public.projects(id) on delete cascade,expires bigint not null);
create table public.guests(id text primary key,link text not null references public.links(id) on delete cascade);
create index by_owner on public.projects(owner,updated desc);
create index guest_link on public.guests(link);
create index sessions_expiry on public.sessions(expires);
create table public.memberships(project text references public.projects on delete cascade, email text not null,permission text check(permission in ('owner','editor','reader')),primary key(project,email));
alter table public.profiles enable row level security;
alter table public.sessions enable row level security;
alter table public.projects enable row level security;
alter table public.links enable row level security;
alter table public.guests enable row level security;
alter table public.memberships enable row level security;
revoke all on public.profiles,public.sessions,public.projects,public.links,public.guests,public.memberships from public, anon, authenticated;
create function public.project_activity() returns trigger language plpgsql security definer set search_path='' as $$
begin
 if tg_op='INSERT' then
 insert into public.memberships values(new.id,new.owner,'owner');
 else
 if new.rev<>old.rev+1 or new.owner<>old.owner then raise exception 'Invalid project update'; end if;
 -- No project data, client identifiers or prices in the broadcast.
 perform realtime.send('{}'::jsonb,'refresh','brief-'||new.id,false);
 end if;
 return new;
end $$;
revoke all on function public.project_activity() from public,anon,authenticated;
create trigger project_event after insert or update on public.projects for each row execute function public.project_activity();
commit;
