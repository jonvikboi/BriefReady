-- BriefReady normalized relational schema migration (002)
-- Extends 001_briefready.sql with UUID-keyed domain tables, strict constraints,
-- integer minor currency units (no floating-point money), timestamps, indexes,
-- immutability triggers, and transactional idempotency tracking.
-- Contributor: Joshua Jose (Team 141 coders, CHRIST University)

begin;

create extension if not exists pgcrypto;

-- Shared updated_at trigger helper
create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at := now();
  return new;
end;
$$;

-- ============================================================================
-- 1. PROFILES (extends 001 public.profiles without breaking existing columns)
-- ============================================================================
alter table public.profiles
  add column if not exists id uuid not null default gen_random_uuid(),
  add column if not exists auth_user_id uuid,
  add column if not exists full_name text not null default '',
  add column if not exists organization text not null default '',
  add column if not exists role text not null default 'developer',
  add column if not exists timezone text not null default 'UTC',
  add column if not exists default_currency text not null default 'INR',
  add column if not exists bio text not null default '',
  add column if not exists created_at timestamptz not null default now(),
  add column if not exists updated_at timestamptz not null default now();

do $$
begin
  if not exists (
    select 1 from pg_constraint where conname = 'profiles_id_unique'
  ) then
    alter table public.profiles add constraint profiles_id_unique unique (id);
  end if;
  if not exists (
    select 1 from pg_constraint where conname = 'profiles_auth_user_id_unique'
  ) then
    alter table public.profiles add constraint profiles_auth_user_id_unique unique (auth_user_id);
  end if;
  if not exists (
    select 1 from pg_constraint where conname = 'profiles_default_currency_check'
  ) then
    alter table public.profiles add constraint profiles_default_currency_check
      check (default_currency in ('INR', 'USD', 'EUR', 'GBP'));
  end if;
end $$;

drop trigger if exists trg_profiles_updated_at on public.profiles;
create trigger trg_profiles_updated_at
  before update on public.profiles
  for each row execute function public.set_updated_at();

-- ============================================================================
-- 2. PROJECTS (extends 001 public.projects with structured relational columns)
-- ============================================================================
alter table public.projects
  add column if not exists project_uuid uuid not null default gen_random_uuid(),
  add column if not exists owner_profile_id uuid references public.profiles(id) on delete set null,
  add column if not exists title text not null default 'Untitled project',
  add column if not exists client_name text not null default '',
  add column if not exists overview text not null default '',
  add column if not exists timeline text not null default '',
  add column if not exists acceptance_criteria text not null default '',
  add column if not exists currency text not null default 'INR',
  add column if not exists stated_budget_minor bigint,
  add column if not exists base_estimate_minor bigint,
  add column if not exists agreed_amount_minor bigint,
  add column if not exists status text not null default 'Draft',
  add column if not exists archived boolean not null default false,
  add column if not exists created_at timestamptz not null default now(),
  add column if not exists updated_at timestamptz not null default now();

do $$
begin
  if not exists (
    select 1 from pg_constraint where conname = 'projects_uuid_unique'
  ) then
    alter table public.projects add constraint projects_uuid_unique unique (project_uuid);
  end if;
  if not exists (
    select 1 from pg_constraint where conname = 'projects_currency_check'
  ) then
    alter table public.projects add constraint projects_currency_check
      check (currency in ('INR', 'USD', 'EUR', 'GBP'));
  end if;
  if not exists (
    select 1 from pg_constraint where conname = 'projects_money_nonnegative_check'
  ) then
    alter table public.projects add constraint projects_money_nonnegative_check
      check (
        (stated_budget_minor is null or stated_budget_minor >= 0)
        and (base_estimate_minor is null or base_estimate_minor >= 0)
        and (agreed_amount_minor is null or agreed_amount_minor >= 0)
      );
  end if;
end $$;

create index if not exists idx_projects_owner_archived_updated
  on public.projects(owner, archived, updated_at desc);

drop trigger if exists trg_projects_updated_at on public.projects;
create trigger trg_projects_updated_at
  before update on public.projects
  for each row execute function public.set_updated_at();

-- ============================================================================
-- 3. PROJECT MEMBERS (RBAC: owner, editor, viewer)
-- ============================================================================
create table if not exists public.project_members (
  id uuid primary key default gen_random_uuid(),
  project_id text not null references public.projects(id) on delete cascade,
  profile_id uuid references public.profiles(id) on delete set null,
  email text not null,
  role text not null check (role in ('owner', 'editor', 'viewer')),
  invited_by text not null default '',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (project_id, email)
);

create index if not exists idx_project_members_email on public.project_members(email);
create index if not exists idx_project_members_project_role on public.project_members(project_id, role);

drop trigger if exists trg_project_members_updated_at on public.project_members;
create trigger trg_project_members_updated_at
  before update on public.project_members
  for each row execute function public.set_updated_at();

-- Backfill any existing memberships from 001
insert into public.project_members (project_id, email, role)
select
  m.project,
  lower(m.email),
  case when m.permission = 'reader' then 'viewer' else m.permission end
from public.memberships m
on conflict (project_id, email) do nothing;

-- ============================================================================
-- 4. SOURCE MESSAGES (Immutable original client messages & clarifications)
-- ============================================================================
create table if not exists public.source_messages (
  id uuid primary key default gen_random_uuid(),
  project_id text not null references public.projects(id) on delete cascade,
  source_key text not null,
  kind text not null default 'original' check (kind in ('original', 'clarification', 'scope_change')),
  raw_text text not null check (length(raw_text) > 0),
  redacted_text text,
  source_date timestamptz not null default now(),
  created_by text not null default '',
  created_at timestamptz not null default now(),
  unique (project_id, source_key)
);

create index if not exists idx_source_messages_project_created
  on public.source_messages(project_id, created_at asc);

create or replace function public.prevent_source_message_mutation()
returns trigger
language plpgsql
as $$
begin
  if new.raw_text is distinct from old.raw_text or new.source_key is distinct from old.source_key then
    raise exception 'Source messages are immutable once stored';
  end if;
  return new;
end;
$$;

drop trigger if exists trg_source_messages_immutable on public.source_messages;
create trigger trg_source_messages_immutable
  before update on public.source_messages
  for each row execute function public.prevent_source_message_mutation();

-- ============================================================================
-- 5. PROJECT ANALYSES (Audit trail of AI/rule extraction runs)
-- ============================================================================
create table if not exists public.project_analyses (
  id uuid primary key default gen_random_uuid(),
  project_id text not null references public.projects(id) on delete cascade,
  source_message_id uuid references public.source_messages(id) on delete set null,
  mode text not null check (mode in ('Manual', 'Limited analysis', 'Assisted analysis')),
  model_name text not null default '',
  schema_version text not null default 'v1',
  warnings jsonb not null default '[]'::jsonb,
  raw_provider_payload jsonb,
  created_at timestamptz not null default now()
);

create index if not exists idx_project_analyses_project_created
  on public.project_analyses(project_id, created_at desc);

-- ============================================================================
-- 6. REQUIREMENTS
-- ============================================================================
create table if not exists public.requirements (
  id uuid primary key default gen_random_uuid(),
  project_id text not null references public.projects(id) on delete cascade,
  item_key text not null,
  title text not null check (length(trim(title)) > 0 and length(title) <= 500),
  detail text not null default '',
  origin text not null default 'Developer entry',
  classification text not null check (
    classification in ('Confirmed', 'Unclear', 'Missing', 'Suggested', 'Excluded')
  ),
  section text not null check (
    section in ('Deliverables', 'Responsibilities', 'Dates', 'Acceptance criteria', 'Budget', 'Context')
  ),
  verification text not null check (
    verification in ('Source matched', 'Needs review', 'Human verified')
  ),
  priority integer not null default 3 check (priority between 1 and 5),
  mandatory boolean not null default false,
  done boolean not null default false,
  position integer not null default 0 check (position >= 0),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (project_id, item_key)
);

create index if not exists idx_requirements_project_section
  on public.requirements(project_id, section, classification);

drop trigger if exists trg_requirements_updated_at on public.requirements;
create trigger trg_requirements_updated_at
  before update on public.requirements
  for each row execute function public.set_updated_at();

-- ============================================================================
-- 7. REQUIREMENT EVIDENCE (Current & historical exact quote spans)
-- ============================================================================
create table if not exists public.requirement_evidence (
  id uuid primary key default gen_random_uuid(),
  project_id text not null references public.projects(id) on delete cascade,
  requirement_id uuid not null references public.requirements(id) on delete cascade,
  source_message_id uuid references public.source_messages(id) on delete set null,
  source_key text not null,
  quote text not null,
  start_offset integer not null check (start_offset >= 0),
  end_offset integer not null check (end_offset >= start_offset),
  is_current boolean not null default true,
  created_at timestamptz not null default now()
);

create index if not exists idx_requirement_evidence_req
  on public.requirement_evidence(requirement_id, is_current);
create index if not exists idx_requirement_evidence_project
  on public.requirement_evidence(project_id);

-- ============================================================================
-- 8. REVIEW SESSIONS (Private hashed-token client review links)
-- ============================================================================
create table if not exists public.review_sessions (
  id uuid primary key default gen_random_uuid(),
  project_id text not null references public.projects(id) on delete cascade,
  token_hash text unique not null,
  status text not null default 'active' check (
    status in ('active', 'submitted', 'stale', 'revoked', 'expired')
  ),
  stale_reason text not null default '',
  selected_card_keys jsonb not null default '[]'::jsonb,
  snapshot_currency text not null default 'INR' check (
    snapshot_currency in ('INR', 'USD', 'EUR', 'GBP')
  ),
  snapshot_budget_minor bigint check (snapshot_budget_minor is null or snapshot_budget_minor >= 0),
  snapshot_base_minor bigint check (snapshot_base_minor is null or snapshot_base_minor >= 0),
  is_delta_review boolean not null default false,
  expires_at timestamptz not null,
  submitted_at timestamptz,
  revoked_at timestamptz,
  created_by text not null default '',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_review_sessions_project_status
  on public.review_sessions(project_id, status, created_at desc);
create index if not exists idx_review_sessions_expires
  on public.review_sessions(expires_at);

drop trigger if exists trg_review_sessions_updated_at on public.review_sessions;
create trigger trg_review_sessions_updated_at
  before update on public.review_sessions
  for each row execute function public.set_updated_at();

-- ============================================================================
-- 9. REVIEW CARDS (Decision prompts shown to developers & selected clients)
-- ============================================================================
create table if not exists public.review_cards (
  id uuid primary key default gen_random_uuid(),
  project_id text not null references public.projects(id) on delete cascade,
  review_session_id uuid references public.review_sessions(id) on delete set null,
  requirement_id uuid references public.requirements(id) on delete set null,
  card_key text not null,
  question text not null check (length(trim(question)) > 0 and length(question) <= 600),
  reason text not null default '',
  group_name text not null default 'Scope',
  kind text not null check (
    kind in ('binary', 'text', 'date', 'amount', 'url', 'radio', 'checkbox')
  ),
  options jsonb not null default '[]'::jsonb,
  position integer not null default 0 check (position >= 0),
  is_selected boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (project_id, card_key)
);

create index if not exists idx_review_cards_project_pos
  on public.review_cards(project_id, position);
create index if not exists idx_review_cards_session
  on public.review_cards(review_session_id);

drop trigger if exists trg_review_cards_updated_at on public.review_cards;
create trigger trg_review_cards_updated_at
  before update on public.review_cards
  for each row execute function public.set_updated_at();

-- ============================================================================
-- 10. REQUIREMENT DEPENDENCIES (Directed typed edges between cards/features)
-- ============================================================================
create table if not exists public.requirement_dependencies (
  id uuid primary key default gen_random_uuid(),
  project_id text not null references public.projects(id) on delete cascade,
  parent_card_id uuid references public.review_cards(id) on delete cascade,
  child_card_id uuid references public.review_cards(id) on delete cascade,
  parent_key text not null,
  child_key text not null,
  relation_type text not null check (
    relation_type in ('Prerequisite', 'Follow-up', 'Alternative', 'Incompatible')
  ),
  created_at timestamptz not null default now(),
  check (parent_key <> child_key),
  unique (project_id, parent_key, child_key)
);

create index if not exists idx_req_dependencies_project
  on public.requirement_dependencies(project_id);

-- ============================================================================
-- 11. FEATURE ESTIMATES (Minor currency units + parallel track + priority)
-- ============================================================================
create table if not exists public.feature_estimates (
  id uuid primary key default gen_random_uuid(),
  project_id text not null references public.projects(id) on delete cascade,
  review_card_id uuid references public.review_cards(id) on delete cascade,
  card_key text not null,
  currency text not null default 'INR' check (currency in ('INR', 'USD', 'EUR', 'GBP')),
  additional_cost_minor bigint check (additional_cost_minor is null or additional_cost_minor >= 0),
  effort_person_days numeric(8, 2) not null default 0 check (effort_person_days >= 0),
  parallel_track text not null default 'main',
  included_in_base boolean not null default false,
  priority integer not null default 3 check (priority between 1 and 5),
  mandatory boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (project_id, card_key)
);

create index if not exists idx_feature_estimates_project
  on public.feature_estimates(project_id);

drop trigger if exists trg_feature_estimates_updated_at on public.feature_estimates;
create trigger trg_feature_estimates_updated_at
  before update on public.feature_estimates
  for each row execute function public.set_updated_at();

-- ============================================================================
-- 12. CLIENT DECISIONS (Append-only decision audit log + active state)
-- ============================================================================
create table if not exists public.client_decisions (
  id uuid primary key default gen_random_uuid(),
  project_id text not null references public.projects(id) on delete cascade,
  review_session_id uuid references public.review_sessions(id) on delete set null,
  review_card_id uuid references public.review_cards(id) on delete set null,
  card_key text not null,
  decision_value text not null,
  sequence_no integer not null check (sequence_no >= 1),
  is_current boolean not null default true,
  is_undone boolean not null default false,
  idempotency_key text,
  actor text not null default 'Client link',
  created_at timestamptz not null default now()
);

create index if not exists idx_client_decisions_project_card
  on public.client_decisions(project_id, card_key, sequence_no desc);
create unique index if not exists idx_client_decisions_idempotency
  on public.client_decisions(project_id, idempotency_key)
  where idempotency_key is not null;

-- ============================================================================
-- 13. PROJECT CONFLICTS
-- ============================================================================
create table if not exists public.project_conflicts (
  id uuid primary key default gen_random_uuid(),
  project_id text not null references public.projects(id) on delete cascade,
  severity text not null check (severity in ('critical', 'warning')),
  conflict_type text not null,
  message text not null,
  affected_keys jsonb not null default '[]'::jsonb,
  resolved boolean not null default false,
  created_at timestamptz not null default now(),
  resolved_at timestamptz
);

create index if not exists idx_project_conflicts_project_resolved
  on public.project_conflicts(project_id, resolved);

-- ============================================================================
-- 14. DISCUSSIONS & DISCUSSION MESSAGES (Requirement-anchored threads)
-- ============================================================================
create table if not exists public.discussions (
  id uuid primary key default gen_random_uuid(),
  project_id text not null references public.projects(id) on delete cascade,
  requirement_id uuid references public.requirements(id) on delete set null,
  review_session_id uuid references public.review_sessions(id) on delete set null,
  anchor_key text not null default '',
  title text not null default '',
  internal_only boolean not null default false,
  status text not null default 'open' check (status in ('open', 'resolved')),
  resolved_by text,
  resolved_at timestamptz,
  created_by text not null default 'Developer',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_discussions_project_status
  on public.discussions(project_id, status, created_at desc);
create index if not exists idx_discussions_anchor
  on public.discussions(project_id, anchor_key);

drop trigger if exists trg_discussions_updated_at on public.discussions;
create trigger trg_discussions_updated_at
  before update on public.discussions
  for each row execute function public.set_updated_at();

create table if not exists public.discussion_messages (
  id uuid primary key default gen_random_uuid(),
  discussion_id uuid not null references public.discussions(id) on delete cascade,
  project_id text not null references public.projects(id) on delete cascade,
  kind text not null default 'message' check (
    kind in ('message', 'meeting_proposal', 'outcome', 'change_request')
  ),
  body text not null check (length(trim(body)) > 0),
  actor text not null,
  confirmed_actors jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists idx_discussion_messages_discussion
  on public.discussion_messages(discussion_id, created_at asc);

-- ============================================================================
-- 15. MEETING PROPOSALS (Proposed slots, auto-agenda, provisional outcomes)
-- ============================================================================
create table if not exists public.meeting_proposals (
  id uuid primary key default gen_random_uuid(),
  project_id text not null references public.projects(id) on delete cascade,
  discussion_id uuid references public.discussions(id) on delete set null,
  review_session_id uuid references public.review_sessions(id) on delete set null,
  title text not null default 'Scope alignment meeting',
  proposed_slots jsonb not null default '[]'::jsonb,
  timezone text not null default 'UTC',
  agenda jsonb not null default '[]'::jsonb,
  status text not null default 'proposed' check (
    status in ('proposed', 'scheduled', 'completed', 'cancelled')
  ),
  provisional_outcome text,
  outcome_confirmed_by jsonb not null default '[]'::jsonb,
  outcome_status text not null default 'none' check (
    outcome_status in ('none', 'provisional', 'confirmed')
  ),
  created_by text not null default 'Developer',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_meeting_proposals_project
  on public.meeting_proposals(project_id, created_at desc);

drop trigger if exists trg_meeting_proposals_updated_at on public.meeting_proposals;
create trigger trg_meeting_proposals_updated_at
  before update on public.meeting_proposals
  for each row execute function public.set_updated_at();

-- ============================================================================
-- 16. BRIEF VERSIONS (Immutable confirmed scope snapshots)
-- ============================================================================
create table if not exists public.brief_versions (
  id uuid primary key default gen_random_uuid(),
  project_id text not null references public.projects(id) on delete cascade,
  review_session_id uuid references public.review_sessions(id) on delete set null,
  version_number integer not null check (version_number >= 1),
  title text not null,
  status text not null check (
    status in ('Draft', 'Awaiting approvals', 'Changes requested', 'Confirmed', 'Superseded')
  ),
  requirements_snapshot jsonb not null default '[]'::jsonb,
  deliverables_snapshot jsonb not null default '[]'::jsonb,
  exclusions_snapshot jsonb not null default '[]'::jsonb,
  responsibilities_snapshot jsonb not null default '[]'::jsonb,
  budget_snapshot jsonb not null default '{}'::jsonb,
  timeline_snapshot text not null default '',
  acceptance_criteria_snapshot text not null default '',
  rows_snapshot jsonb not null default '{}'::jsonb,
  diff_snapshot jsonb not null default '{}'::jsonb,
  source_evidence_snapshot jsonb not null default '{}'::jsonb,
  approvals jsonb not null default '{}'::jsonb,
  developer_confirmed_at timestamptz,
  client_confirmed_at timestamptz,
  created_at timestamptz not null default now(),
  unique (project_id, version_number)
);

create index if not exists idx_brief_versions_project_number
  on public.brief_versions(project_id, version_number desc);

create or replace function public.prevent_confirmed_version_mutation()
returns trigger
language plpgsql
as $$
begin
  if old.status = 'Confirmed' then
    raise exception 'Confirmed brief version % cannot be modified in place', old.version_number;
  end if;
  if new.requirements_snapshot is distinct from old.requirements_snapshot
     or new.deliverables_snapshot is distinct from old.deliverables_snapshot
     or new.exclusions_snapshot is distinct from old.exclusions_snapshot
     or new.budget_snapshot is distinct from old.budget_snapshot
     or new.rows_snapshot is distinct from old.rows_snapshot then
    raise exception 'Brief version snapshots are immutable once created';
  end if;
  return new;
end;
$$;

drop trigger if exists trg_brief_versions_immutable on public.brief_versions;
create trigger trg_brief_versions_immutable
  before update on public.brief_versions
  for each row execute function public.prevent_confirmed_version_mutation();

-- ============================================================================
-- 17. SCOPE CHANGE REQUESTS
-- ============================================================================
create table if not exists public.scope_change_requests (
  id uuid primary key default gen_random_uuid(),
  project_id text not null references public.projects(id) on delete cascade,
  baseline_version_id uuid references public.brief_versions(id) on delete set null,
  baseline_version_number integer not null check (baseline_version_number >= 1),
  source_message_id uuid references public.source_messages(id) on delete set null,
  change_key text not null,
  request_text text not null check (length(trim(request_text)) > 0),
  prior_reference text not null default '',
  classification text not null check (
    classification in (
      'Already included',
      'Previously excluded',
      'New requirement',
      'Modified requirement',
      'Clarification required'
    )
  ),
  status text not null default 'open' check (status in ('open', 'merged', 'dismissed')),
  delta_review_session_id uuid references public.review_sessions(id) on delete set null,
  created_by text not null default 'Developer',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (project_id, change_key)
);

create index if not exists idx_scope_changes_project_status
  on public.scope_change_requests(project_id, status, created_at desc);

drop trigger if exists trg_scope_change_requests_updated_at on public.scope_change_requests;
create trigger trg_scope_change_requests_updated_at
  before update on public.scope_change_requests
  for each row execute function public.set_updated_at();

-- ============================================================================
-- 18. ACTIVITY LOGS & IDEMPOTENCY KEYS
-- ============================================================================
create table if not exists public.activity_logs (
  id uuid primary key default gen_random_uuid(),
  project_id text not null references public.projects(id) on delete cascade,
  actor text not null,
  action text not null,
  rev integer not null check (rev >= 0),
  entity_type text not null default 'project',
  entity_id text not null default '',
  summary text not null default '',
  estimate_minor bigint,
  currency text,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists idx_activity_logs_project_rev
  on public.activity_logs(project_id, rev desc);
create index if not exists idx_activity_logs_project_created
  on public.activity_logs(project_id, created_at desc);

create table if not exists public.idempotency_keys (
  project_id text not null references public.projects(id) on delete cascade,
  idempotency_key text not null,
  action text not null,
  response_rev integer not null,
  created_at timestamptz not null default now(),
  primary key (project_id, idempotency_key)
);

commit;
