import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager, nullcontext
from threading import Lock
from datetime import datetime, timezone
from uuid import uuid4

import httpx
from fastapi import HTTPException


def deny(msg="Access denied", status=403):
    raise HTTPException(status, msg)


def digest(t):
    return hashlib.sha256(t.encode()).hexdigest()


def secret():
    return secrets.token_urlsafe(32)


def password(value, salt):
    return hashlib.scrypt(value.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()


def remote():
    return bool(os.getenv("SUPABASE_URL") and _supabase_key())


def _supabase_key():
    return (
        os.getenv("SUPABASE_SERVER_SECRET")
        or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        or os.getenv("SUPABASE_ANON_KEY")
        or ""
    )


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _epoch_to_iso(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


def is_postgres():
    return bool(os.getenv("DATABASE_URL"))


_pool_lock = Lock()
_pool = None


def _postgres_pool(url):
    from psycopg_pool import ConnectionPool

    global _pool
    with _pool_lock:
        if _pool is None or _pool.conninfo != url:
            if _pool is not None:
                _pool.close()
            _pool = ConnectionPool(
                url, min_size=0, max_size=5, max_idle=120, timeout=10,
                kwargs={"connect_timeout": 8}, open=True,
                check=ConnectionPool.check_connection,
            )
        return _pool


@contextmanager
def transaction():
    url = os.getenv("DATABASE_URL")
    manager = (_postgres_pool(url).connection() if url else
               closing(sqlite3.connect(os.getenv("DB_PATH", "briefready.db"), timeout=15)))
    with manager as conn:
        def sql(q, *args):
            return conn.execute(q.replace("?", "%s") if url else q, args)

        sql.pipeline = conn.pipeline if url else nullcontext
        if not url:
            sql("PRAGMA foreign_keys=ON")
            sql("PRAGMA busy_timeout=15000")
            sql("BEGIN IMMEDIATE")
            for stmt in schema.split(";"):
                if stmt.strip():
                    sql(stmt)
            _ensure_sqlite_columns(sql)
        yield sql
        if not url:
            conn.commit()


def _ensure_sqlite_columns(sql):
    """Idempotently evolve existing local SQLite databases created before migration 002."""
    profile_cols = {
        row[1] for row in sql("PRAGMA table_info(profiles)").fetchall()
    }
    add_profile = [
        ("id", "text"),
        ("full_name", "text default ''"),
        ("organization", "text default ''"),
        ("role", "text default 'developer'"),
        ("timezone", "text default 'UTC'"),
        ("default_currency", "text default 'INR'"),
        ("bio", "text default ''"),
        ("created_at", "text default ''"),
        ("updated_at", "text default ''"),
    ]
    for col, col_type in add_profile:
        if col not in profile_cols:
            sql(f"alter table profiles add column {col} {col_type}")


schema = """
create table if not exists profiles(
    email text primary key,
    salt text,
    hash text,
    recovery text,
    id text,
    full_name text not null default '',
    organization text not null default '',
    role text not null default 'developer',
    timezone text not null default 'UTC',
    default_currency text not null default 'INR',
    bio text not null default '',
    created_at text not null default '',
    updated_at text not null default ''
);
create table if not exists sessions(
    id text primary key,
    email text not null,
    expires bigint not null
);
create table if not exists guest_workspaces(
    id text primary key,
    owner_key text unique not null,
    expires bigint not null,
    claimed_by text,
    created_at text not null default '',
    updated_at text not null default ''
);
create table if not exists projects(
    id text primary key,
    owner text not null,
    body text not null,
    rev integer not null check(rev >= 0),
    updated text not null
);
create table if not exists links(
    id text primary key,
    project text not null references projects(id) on delete cascade,
    expires bigint not null
);
create table if not exists guests(
    id text primary key,
    link text not null references links(id) on delete cascade
);
create table if not exists project_members(
    id text primary key,
    project_id text not null references projects(id) on delete cascade,
    email text not null,
    role text not null check(role in ('owner','editor','viewer')),
    invited_by text not null default '',
    created_at text not null default '',
    updated_at text not null default '',
    unique(project_id, email)
);
create table if not exists source_messages(
    id text primary key,
    project_id text not null references projects(id) on delete cascade,
    source_key text not null,
    kind text not null default 'original',
    raw_text text not null,
    redacted_text text,
    source_date text not null,
    created_by text not null default '',
    created_at text not null default '',
    unique(project_id, source_key)
);
create table if not exists project_analyses(
    id text primary key,
    project_id text not null references projects(id) on delete cascade,
    source_message_id text references source_messages(id) on delete set null,
    mode text not null,
    model_name text not null default '',
    schema_version text not null default 'v1',
    warnings text not null default '[]',
    raw_provider_payload text,
    created_at text not null default ''
);
create table if not exists requirements(
    id text primary key,
    project_id text not null references projects(id) on delete cascade,
    item_key text not null,
    title text not null,
    detail text not null default '',
    origin text not null default 'Developer entry',
    classification text not null,
    section text not null,
    verification text not null,
    priority integer not null default 3,
    mandatory integer not null default 0,
    done integer not null default 0,
    position integer not null default 0,
    created_at text not null default '',
    updated_at text not null default '',
    unique(project_id, item_key)
);
create table if not exists requirement_evidence(
    id text primary key,
    project_id text not null references projects(id) on delete cascade,
    requirement_id text not null references requirements(id) on delete cascade,
    source_message_id text references source_messages(id) on delete set null,
    source_key text not null,
    quote text not null,
    start_offset integer not null,
    end_offset integer not null,
    is_current integer not null default 1,
    created_at text not null default ''
);
create table if not exists review_sessions(
    id text primary key,
    project_id text not null references projects(id) on delete cascade,
    token_hash text unique not null,
    status text not null default 'active',
    stale_reason text not null default '',
    selected_card_keys text not null default '[]',
    snapshot_currency text not null default 'INR',
    snapshot_budget_minor integer,
    snapshot_base_minor integer,
    is_delta_review integer not null default 0,
    expires_at text not null,
    submitted_at text,
    revoked_at text,
    created_by text not null default '',
    created_at text not null default '',
    updated_at text not null default ''
);
create table if not exists review_cards(
    id text primary key,
    project_id text not null references projects(id) on delete cascade,
    review_session_id text references review_sessions(id) on delete set null,
    requirement_id text references requirements(id) on delete set null,
    card_key text not null,
    question text not null,
    reason text not null default '',
    group_name text not null default 'Scope',
    kind text not null,
    options text not null default '[]',
    position integer not null default 0,
    is_selected integer not null default 0,
    created_at text not null default '',
    updated_at text not null default '',
    unique(project_id, card_key)
);
create table if not exists requirement_dependencies(
    id text primary key,
    project_id text not null references projects(id) on delete cascade,
    parent_card_id text references review_cards(id) on delete cascade,
    child_card_id text references review_cards(id) on delete cascade,
    parent_key text not null,
    child_key text not null,
    relation_type text not null,
    created_at text not null default '',
    unique(project_id, parent_key, child_key)
);
create table if not exists feature_estimates(
    id text primary key,
    project_id text not null references projects(id) on delete cascade,
    review_card_id text references review_cards(id) on delete cascade,
    card_key text not null,
    currency text not null default 'INR',
    additional_cost_minor integer,
    effort_person_days real not null default 0,
    parallel_track text not null default 'main',
    included_in_base integer not null default 0,
    priority integer not null default 3,
    mandatory integer not null default 0,
    created_at text not null default '',
    updated_at text not null default '',
    unique(project_id, card_key)
);
create table if not exists client_decisions(
    id text primary key,
    project_id text not null references projects(id) on delete cascade,
    review_session_id text references review_sessions(id) on delete set null,
    review_card_id text references review_cards(id) on delete set null,
    card_key text not null,
    decision_value text not null,
    sequence_no integer not null,
    is_current integer not null default 1,
    is_undone integer not null default 0,
    idempotency_key text,
    actor text not null default 'Client link',
    created_at text not null default ''
);
create table if not exists project_conflicts(
    id text primary key,
    project_id text not null references projects(id) on delete cascade,
    severity text not null,
    conflict_type text not null,
    message text not null,
    affected_keys text not null default '[]',
    resolved integer not null default 0,
    created_at text not null default '',
    resolved_at text
);
create table if not exists discussions(
    id text primary key,
    project_id text not null references projects(id) on delete cascade,
    requirement_id text references requirements(id) on delete set null,
    review_session_id text references review_sessions(id) on delete set null,
    anchor_key text not null default '',
    title text not null default '',
    internal_only integer not null default 0,
    status text not null default 'open',
    resolved_by text,
    resolved_at text,
    created_by text not null default 'Developer',
    created_at text not null default '',
    updated_at text not null default ''
);
create table if not exists discussion_messages(
    id text primary key,
    discussion_id text not null references discussions(id) on delete cascade,
    project_id text not null references projects(id) on delete cascade,
    kind text not null default 'message',
    body text not null,
    actor text not null,
    confirmed_actors text not null default '[]',
    created_at text not null default ''
);
create table if not exists meeting_proposals(
    id text primary key,
    project_id text not null references projects(id) on delete cascade,
    discussion_id text references discussions(id) on delete set null,
    review_session_id text references review_sessions(id) on delete set null,
    title text not null default 'Scope alignment meeting',
    proposed_slots text not null default '[]',
    timezone text not null default 'UTC',
    agenda text not null default '[]',
    status text not null default 'proposed',
    provisional_outcome text,
    outcome_confirmed_by text not null default '[]',
    outcome_status text not null default 'none',
    created_by text not null default 'Developer',
    created_at text not null default '',
    updated_at text not null default ''
);
create table if not exists brief_versions(
    id text primary key,
    project_id text not null references projects(id) on delete cascade,
    review_session_id text references review_sessions(id) on delete set null,
    version_number integer not null,
    title text not null,
    status text not null,
    requirements_snapshot text not null default '[]',
    deliverables_snapshot text not null default '[]',
    exclusions_snapshot text not null default '[]',
    responsibilities_snapshot text not null default '[]',
    budget_snapshot text not null default '{}',
    timeline_snapshot text not null default '',
    acceptance_criteria_snapshot text not null default '',
    rows_snapshot text not null default '{}',
    diff_snapshot text not null default '{}',
    source_evidence_snapshot text not null default '{}',
    approvals text not null default '{}',
    developer_confirmed_at text,
    client_confirmed_at text,
    created_at text not null default '',
    unique(project_id, version_number)
);
create table if not exists scope_change_requests(
    id text primary key,
    project_id text not null references projects(id) on delete cascade,
    baseline_version_id text references brief_versions(id) on delete set null,
    baseline_version_number integer not null,
    source_message_id text references source_messages(id) on delete set null,
    change_key text not null,
    request_text text not null,
    prior_reference text not null default '',
    classification text not null,
    status text not null default 'open',
    delta_review_session_id text references review_sessions(id) on delete set null,
    created_by text not null default 'Developer',
    created_at text not null default '',
    updated_at text not null default '',
    unique(project_id, change_key)
);
create table if not exists activity_logs(
    id text primary key,
    project_id text not null references projects(id) on delete cascade,
    actor text not null,
    action text not null,
    rev integer not null,
    entity_type text not null default 'project',
    entity_id text not null default '',
    summary text not null default '',
    estimate_minor integer,
    currency text,
    metadata text not null default '{}',
    created_at text not null default ''
);
create table if not exists idempotency_keys(
    project_id text not null references projects(id) on delete cascade,
    idempotency_key text not null,
    action text not null,
    response_rev integer not null,
    created_at text not null default '',
    primary key(project_id, idempotency_key)
);
create index if not exists by_owner on projects(owner);
create index if not exists idx_pm_email on project_members(email);
create index if not exists idx_pm_project on project_members(project_id);
create index if not exists idx_sessions_expires on sessions(expires);
create index if not exists idx_guest_workspaces_expires on guest_workspaces(expires);
create index if not exists idx_reqs_project on requirements(project_id);
create index if not exists idx_cards_project on review_cards(project_id);
create index if not exists idx_decisions_project on client_decisions(project_id, card_key);
create index if not exists idx_discussions_project on discussions(project_id, status);
create index if not exists idx_activity_project on activity_logs(project_id, rev);
"""


# ---------------------------------------------------------------------------
# Authentication & Profile Management
# ---------------------------------------------------------------------------


def _verify_supabase_bearer(token: str) -> str | None:
    if not token or not remote():
        return None
    try:
        r = httpx.get(
            os.environ["SUPABASE_URL"].rstrip("/") + "/auth/v1/user",
            headers={
                "apikey": _supabase_key(),
                "Authorization": "Bearer " + token,
            },
            timeout=6.0,
        )
        if r.is_success:
            email = (r.json().get("email") or "").strip().lower()
            if email:
                return email
    except Exception:
        return None
    return None


def ensure_profile(db, email: str, full_name: str = "") -> dict:
    email = email.strip().lower()
    now_iso = _now_iso()
    row = db(
        "select id, email, full_name, organization, role, timezone, default_currency, bio, created_at, updated_at from profiles where email=?",
        email,
    ).fetchone()
    if not row:
        pid = str(uuid4())
        db(
            "insert into profiles(email, salt, hash, recovery, id, full_name, organization, role, timezone, default_currency, bio, created_at, updated_at) values(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            email,
            "",
            "",
            "",
            pid,
            full_name,
            "",
            "developer",
            "UTC",
            "INR",
            "",
            now_iso,
            now_iso,
        )
        row = db(
            "select id, email, full_name, organization, role, timezone, default_currency, bio, created_at, updated_at from profiles where email=?",
            email,
        ).fetchone()
    elif not row[0]:
        pid = str(uuid4())
        db(
            "update profiles set id=?, created_at=coalesce(nullif(created_at,''),?), updated_at=? where email=?",
            pid,
            now_iso,
            now_iso,
            email,
        )
        row = db(
            "select id, email, full_name, organization, role, timezone, default_currency, bio, created_at, updated_at from profiles where email=?",
            email,
        ).fetchone()
    return dict(
        id=str(row[0]),
        email=row[1],
        full_name=row[2] or "",
        organization=row[3] or "",
        role=row[4] or "developer",
        timezone=row[5] or "UTC",
        default_currency=row[6] or "INR",
        bio=row[7] or "",
        remote_auth=remote(),
        created_at=str(row[8] or now_iso),
        updated_at=str(row[9] or now_iso),
    )


def update_profile(db, email: str, patch) -> dict:
    current = ensure_profile(db, email)
    updates = {
        "full_name": patch.full_name if patch.full_name is not None else current["full_name"],
        "organization": patch.organization
        if patch.organization is not None
        else current["organization"],
        "timezone": patch.timezone if patch.timezone is not None else current["timezone"],
        "default_currency": patch.default_currency
        if patch.default_currency is not None
        else current["default_currency"],
        "bio": patch.bio if patch.bio is not None else current["bio"],
        "updated_at": _now_iso(),
    }
    db(
        "update profiles set full_name=?, organization=?, timezone=?, default_currency=?, bio=?, updated_at=? where email=?",
        updates["full_name"],
        updates["organization"],
        updates["timezone"],
        updates["default_currency"],
        updates["bio"],
        updates["updated_at"],
        email.strip().lower(),
    )
    return ensure_profile(db, email)


def account(db, token: str, bearer: str = ""):
    candidate = (token or "").strip()
    if candidate:
        row = db(
            "select email from sessions where id=? and expires>?",
            digest(candidate),
            int(time.time()),
        ).fetchone()
        if row:
            return row[0]
    bearer_token = (bearer or "").strip()
    if bearer_token:
        row = db(
            "select email from sessions where id=? and expires>?",
            digest(bearer_token),
            int(time.time()),
        ).fetchone()
        if row:
            return row[0]
        sb_email = _verify_supabase_bearer(bearer_token)
        if sb_email:
            ensure_profile(db, sb_email)
            return sb_email
    deny("Sign in again to continue.", 401)


def auth(db, op, a):
    email = a.email.strip().lower()
    if email.endswith("@guest.invalid"):
        deny("Guest access is tied to the original browser.", 403)
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or len(a.password) < 8:
        deny("Enter a valid email and at least eight password characters.", 422)
    code = ""
    now_iso = _now_iso()
    if remote():
        endpoint = {
            "register": "signup",
            "login": "token?grant_type=password",
            "reset": "verify",
        }[op]
        headers = {"apikey": _supabase_key()}
        base = os.environ["SUPABASE_URL"].rstrip("/") + "/auth/v1/"
        data = (
            dict(email=email, password=a.password)
            if op != "reset"
            else dict(email=email, token=a.code, type="recovery")
        )
        r = httpx.post(base + endpoint, headers=headers, json=data, timeout=10.0)
        if not r.is_success:
            try:
                payload = r.json()
            except ValueError:
                payload = {}
            code = payload.get("error_code") if isinstance(payload, dict) else None
            if op == "register":
                if r.status_code == 429 or code in ("over_email_send_rate_limit", "over_request_rate_limit"):
                    deny("Too many attempts. Check your inbox and spam for an earlier confirmation email before trying again later.", 429)
                if code == "weak_password":
                    deny("Choose a stronger password with a mix of letters, numbers and symbols.", 422)
                if code == "email_address_invalid":
                    deny("Check the email address and try again.", 422)
                if code in ("signup_disabled", "email_provider_disabled"):
                    deny("Email signup is currently disabled. Contact the project administrator.", 403)
                deny("Signup could not be completed. If you already registered, check your inbox and spam for a confirmation link, then sign in.", 403)
            if op == "login" and code == "email_not_confirmed":
                deny("Confirm your email before signing in. Check your inbox and spam for the confirmation link.", 401)
            deny("Check your details and email confirmation.", 401 if op == "login" else 403)
        payload = r.json()
        if not payload.get("access_token"):
            deny("Check your inbox and spam for a confirmation link. Open it in another tab, then return here and sign in.", 401)
        if op == "reset":
            headers["Authorization"] = "Bearer " + payload["access_token"]
            if not httpx.put(
                base + "user", headers=headers, json={"password": a.password}, timeout=10.0
            ).is_success:
                deny("Could not reset password.")
        ensure_profile(db, email)
    else:
        row = db(
            "select salt,hash,recovery,id from profiles where email=?", email
        ).fetchone()
        if op == "login":
            if not row or not row[0] or not hmac.compare_digest(password(a.password, row[0]), row[1]):
                deny("Check your email and password.", 401)
        else:
            if op == "register" and row and row[1]:
                deny("Account already exists. Sign in.")
            if op == "reset" and (
                not row or not row[2] or not hmac.compare_digest(row[2], digest(a.code))
            ):
                deny("Invalid recovery code.")
            salt = secret()
            code = secret()
            pid = (row[3] if row and row[3] else None) or str(uuid4())
            db(
                "insert into profiles(email,salt,hash,recovery,id,created_at,updated_at) values(?,?,?,?,?,?,?) "
                "on conflict(email) do update set salt=excluded.salt,hash=excluded.hash,recovery=excluded.recovery,updated_at=excluded.updated_at",
                email,
                salt,
                password(a.password, salt),
                digest(code),
                pid,
                now_iso,
                now_iso,
            )
    if op == "reset":
        db("delete from sessions where email=?", email)
    token = issue_session(db, email, 86400)
    return token, dict(email=email, recovery=code)


def issue_session(db, email, lifetime):
    token = secret()
    db("delete from sessions where expires<=?", int(time.time()))
    db(
        "insert into sessions(id,email,expires) values(?,?,?)",
        digest(token),
        email,
        int(time.time()) + lifetime,
    )
    ensure_profile(db, email)
    return token


# ---------------------------------------------------------------------------
# Guest Workspaces (Temporary, DB-backed, Claimable)
# ---------------------------------------------------------------------------

GUEST_TTL_SECONDS = 7 * 86400
MAX_GUEST_PROJECTS = 10


def cleanup_expired_guests(db):
    now_ts = int(time.time())
    expired = db(
        "select owner_key from guest_workspaces where expires<=? and claimed_by is null",
        now_ts,
    ).fetchall()
    for (owner_key,) in expired:
        db("delete from projects where owner=?", owner_key)
    db(
        "delete from guest_workspaces where expires<=? and claimed_by is null",
        now_ts,
    )


def get_guest_workspace(db, token: str) -> dict | None:
    candidate = (token or "").strip()
    if not candidate:
        return None
    now_ts = int(time.time())
    row = db(
        "select id, owner_key, expires, claimed_by from guest_workspaces where id=? and expires>? and claimed_by is null",
        digest(candidate),
        now_ts,
    ).fetchone()
    if not row:
        return None
    return dict(id=row[0], owner_key=row[1], expires=int(row[2]), claimed_by=row[3])


def get_guest_expiry_for_owner(db, owner_key: str) -> int | None:
    if not owner_key.startswith("guest:"):
        return None
    row = db(
        "select expires from guest_workspaces where owner_key=? and claimed_by is null",
        owner_key,
    ).fetchone()
    return int(row[0]) if row else None


def create_or_get_guest_workspace(db, existing_token: str = "") -> tuple[str | None, dict]:
    cleanup_expired_guests(db)
    existing = get_guest_workspace(db, existing_token)
    if existing:
        db(
            "update guest_workspaces set updated_at=? where id=?",
            _now_iso(),
            existing["id"],
        )
        return None, existing
    token = secret()
    owner_key = f"guest:{uuid4().hex}"
    expires = int(time.time()) + GUEST_TTL_SECONDS
    now_iso = _now_iso()
    gid = digest(token)
    db(
        "insert into guest_workspaces(id, owner_key, expires, claimed_by, created_at, updated_at) values(?,?,?,?,?,?)",
        gid,
        owner_key,
        expires,
        None,
        now_iso,
        now_iso,
    )
    return token, dict(id=gid, owner_key=owner_key, expires=expires, claimed_by=None)


def claim_guest_projects(db, guest_token: str, email: str) -> list[str]:
    gw = get_guest_workspace(db, guest_token)
    if not gw:
        return []
    clean_email = email.strip().lower()
    owner_key = gw["owner_key"]
    rows = db(
        "select id, body from projects where owner=?",
        owner_key,
    ).fetchall()
    claimed_ids: list[str] = []
    now_iso = _now_iso()
    for pid, body in rows:
        p = json.loads(body)
        p["owner"] = clean_email
        p["rev"] = int(p.get("rev", 0)) + 1
        p["updated"] = now_iso
        d = p.get("draft") or {}
        p.setdefault("history", []).append(
            dict(
                actor=clean_email,
                date=now_iso,
                action="claim_guest_project",
                id=pid,
                value="Saved to registered account",
                rev=p["rev"],
                estimate=None,
                currency=d.get("currency", "INR"),
                version=0,
                question="",
            )
        )
        if is_postgres():
            db(
                "update projects set owner=?, body=?, rev=?, updated=? where id=?",
                clean_email,
                json.dumps(p),
                p["rev"],
                now_iso,
                pid,
            )
        else:
            db(
                "update projects set owner=?, body=?, rev=?, updated=? where id=?",
                clean_email,
                json.dumps(p),
                p["rev"],
                now_iso,
                pid,
            )
        db(
            "delete from project_members where project_id=? and lower(email)=?",
            pid,
            owner_key.lower(),
        )
        db(
            "update source_messages set created_by=? where project_id=? and lower(created_by)=?",
            clean_email,
            pid,
            owner_key.lower(),
        )
        db(
            "update review_sessions set created_by=? where project_id=? and lower(created_by)=?",
            clean_email,
            pid,
            owner_key.lower(),
        )
        db(
            "update scope_change_requests set created_by=? where project_id=? and lower(created_by)=?",
            clean_email,
            pid,
            owner_key.lower(),
        )
        sync_project_relations(db, p)
        claimed_ids.append(pid)
    db(
        "update guest_workspaces set claimed_by=?, updated_at=? where id=?",
        clean_email,
        now_iso,
        gw["id"],
    )
    return claimed_ids


# ---------------------------------------------------------------------------
# Project Membership & RBAC
# ---------------------------------------------------------------------------


def get_project_role(db, pid: str, email: str, owner_email: str = "") -> str | None:
    target = email.strip().lower()
    if owner_email and owner_email.strip().lower() == target:
        return "owner"
    row = db(
        "select role from project_members where project_id=? and lower(email)=?",
        pid,
        target,
    ).fetchone()
    if row:
        return row[0]
    proj = db("select owner from projects where id=?", pid).fetchone()
    if proj and proj[0].strip().lower() == target:
        return "owner"
    return None


def list_members(db, pid: str) -> list[dict]:
    rows = db(
        "select id, project_id, email, role, invited_by, created_at from project_members where project_id=? order by case role when 'owner' then 0 when 'editor' then 1 else 2 end, email asc",
        pid,
    ).fetchall()
    return [
        dict(
            id=str(r[0]),
            project_id=r[1],
            email=r[2],
            role=r[3],
            invited_by=r[4] or "",
            created_at=str(r[5] or ""),
        )
        for r in rows
    ]


def add_member(db, pid: str, email: str, role: str, invited_by: str) -> dict:
    clean_email = email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", clean_email):
        deny("Enter a valid collaborator email address.", 422)
    if role not in ("editor", "viewer"):
        deny("Role must be editor or viewer.", 422)
    proj = db("select owner from projects where id=?", pid).fetchone()
    if not proj:
        deny("Project unavailable.", 404)
    if proj[0].strip().lower() == clean_email:
        deny("Project owner already has full access.", 409)
    now_iso = _now_iso()
    mid = str(uuid4())
    db(
        "insert into project_members(id, project_id, email, role, invited_by, created_at, updated_at) values(?,?,?,?,?,?,?) "
        "on conflict(project_id, email) do update set role=excluded.role, updated_at=excluded.updated_at",
        mid,
        pid,
        clean_email,
        role,
        invited_by.strip().lower(),
        now_iso,
        now_iso,
    )
    row = db(
        "select id, project_id, email, role, invited_by, created_at from project_members where project_id=? and email=?",
        pid,
        clean_email,
    ).fetchone()
    return dict(
        id=str(row[0]),
        project_id=row[1],
        email=row[2],
        role=row[3],
        invited_by=row[4] or "",
        created_at=str(row[5] or ""),
    )


def update_member_role(db, pid: str, email: str, role: str) -> dict:
    clean_email = email.strip().lower()
    if role not in ("editor", "viewer"):
        deny("Role must be editor or viewer.", 422)
    existing = db(
        "select id, role from project_members where project_id=? and lower(email)=?",
        pid,
        clean_email,
    ).fetchone()
    if not existing:
        deny("Member not found.", 404)
    if existing[1] == "owner":
        deny("Cannot downgrade project owner.", 400)
    db(
        "update project_members set role=?, updated_at=? where project_id=? and lower(email)=?",
        role,
        _now_iso(),
        pid,
        clean_email,
    )
    row = db(
        "select id, project_id, email, role, invited_by, created_at from project_members where project_id=? and lower(email)=?",
        pid,
        clean_email,
    ).fetchone()
    return dict(
        id=str(row[0]),
        project_id=row[1],
        email=row[2],
        role=row[3],
        invited_by=row[4] or "",
        created_at=str(row[5] or ""),
    )


def remove_member(db, pid: str, email: str):
    clean_email = email.strip().lower()
    existing = db(
        "select role from project_members where project_id=? and lower(email)=?",
        pid,
        clean_email,
    ).fetchone()
    if not existing:
        deny("Member not found.", 404)
    if existing[0] == "owner":
        deny("Cannot remove project owner.", 400)
    db(
        "delete from project_members where project_id=? and lower(email)=?",
        pid,
        clean_email,
    )


def list_accessible_project_ids(db, email: str) -> list[str]:
    clean = email.strip().lower()
    rows = db(
        "select distinct p.id, p.updated from projects p "
        "left join project_members pm on pm.project_id = p.id "
        "where lower(p.owner)=? or lower(pm.email)=? "
        "order by p.updated desc",
        clean,
        clean,
    ).fetchall()
    return [r[0] for r in rows]


# ---------------------------------------------------------------------------
# Transactional Project Load / Save + Normalized Relational Projection
# ---------------------------------------------------------------------------


def load(db, pid, owner=None, required_roles=("owner", "editor", "viewer")):
    r = db(
        "select body from projects where id=?"
        + (" for update" if is_postgres() else ""),
        pid,
    ).fetchone()
    if not r:
        deny("Project unavailable.", 404)
    p = json.loads(r[0])
    if owner:
        role = get_project_role(db, pid, owner, p.get("owner", ""))
        if not role or role not in required_roles:
            deny("Access denied", 403)
    return p


def _json_param(value):
    return json.dumps(value)


def sync_project_relations(db, p: dict):
    """Synchronize normalized relational tables transactionally with the project aggregate."""
    pid = p["id"]
    draft = p.get("draft") or {}
    meta = p.get("meta") or {}
    req_meta = meta.get("requirements") or {}
    est_meta = meta.get("estimates") or {}
    now_iso = p.get("updated") or _now_iso()
    owner_email = p["owner"].strip().lower()
    pg = is_postgres()

    # 1. Owner membership row
    db(
        "insert into project_members(id, project_id, email, role, invited_by, created_at, updated_at) "
        "values(?,?,?,?,?,?,?) on conflict(project_id, email) do nothing",
        str(uuid4()),
        pid,
        owner_email,
        "owner",
        owner_email,
        now_iso,
        now_iso,
    )

    # Queue independent reads before fetching so PostgreSQL can send them together.
    existing_analysis_cursor = db(
        "select count(*) from project_analyses where project_id=?", pid
    )
    existing_req_rows_cursor = db(
        "select id, item_key from requirements where project_id=?", pid
    )
    existing_card_rows_cursor = db(
        "select id, card_key from review_cards where project_id=?", pid
    )

    # 2. Immutable source_messages (append-only; never overwrites raw_text)
    source_id_map: dict[str, str] = {}
    for idx, src in enumerate(draft.get("sources") or []):
        skey = src["id"]
        existing = db(
            "select id from source_messages where project_id=? and source_key=?",
            pid,
            skey,
        ).fetchone()
        if existing:
            source_id_map[skey] = str(existing[0])
        else:
            sid = str(uuid4())
            kind = "original" if idx == 0 else "clarification"
            if any(c.get("id") == skey for c in (p.get("changes") or [])):
                kind = "scope_change"
            db(
                "insert into source_messages(id, project_id, source_key, kind, raw_text, redacted_text, source_date, created_by, created_at) "
                "values(?,?,?,?,?,?,?,?,?)",
                sid,
                pid,
                skey,
                kind,
                src["text"],
                src["text"],
                src.get("date") or now_iso,
                owner_email,
                now_iso,
            )
            source_id_map[skey] = sid

    # 3. Project analysis audit row (insert once when project is first saved or new analysis recorded)
    existing_analysis = existing_analysis_cursor.fetchone()[0]
    if existing_analysis == 0:
        first_src_id = (
            source_id_map.get(draft["sources"][0]["id"])
            if draft.get("sources")
            else None
        )
        db(
            "insert into project_analyses(id, project_id, source_message_id, mode, model_name, schema_version, warnings, created_at) "
            "values(?,?,?,?,?,?,?,?)",
            str(uuid4()),
            pid,
            first_src_id,
            draft.get("mode") or "Manual",
            draft.get("model") or "",
            "v1",
            _json_param(draft.get("warnings") or []),
            now_iso,
        )

    # 4. Requirements & Evidence
    existing_req_rows = existing_req_rows_cursor.fetchall()
    req_by_key = {row[1]: row for row in existing_req_rows}
    req_id_map: dict[str, str] = {}
    current_item_keys = set()
    for pos, item in enumerate(draft.get("items") or []):
        ikey = item["id"]
        current_item_keys.add(ikey)
        rm = req_meta.get(ikey) or {}
        priority = int(rm.get("priority", 3))
        mandatory = bool(rm.get("mandatory", False))
        done = bool(item.get("done", False))
        existing = req_by_key.get(ikey)
        if existing:
            rid = str(existing[0])
            db(
                "update requirements set title=?, detail=?, origin=?, classification=?, section=?, verification=?, priority=?, mandatory=?, done=?, position=?, updated_at=? where id=?",
                item["title"],
                item.get("detail", ""),
                item.get("origin", "Developer entry"),
                item.get("classification", "Suggested"),
                item.get("section", "Deliverables"),
                item.get("verification", "Needs review"),
                priority,
                mandatory if pg else int(mandatory),
                done if pg else int(done),
                pos,
                now_iso,
                rid,
            )
        else:
            rid = str(uuid4())
            db(
                "insert into requirements(id, project_id, item_key, title, detail, origin, classification, section, verification, priority, mandatory, done, position, created_at, updated_at) "
                "values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                rid,
                pid,
                ikey,
                item["title"],
                item.get("detail", ""),
                item.get("origin", "Developer entry"),
                item.get("classification", "Suggested"),
                item.get("section", "Deliverables"),
                item.get("verification", "Needs review"),
                priority,
                mandatory if pg else int(mandatory),
                done if pg else int(done),
                pos,
                now_iso,
                now_iso,
            )
        req_id_map[ikey] = rid
        # Sync requirement_evidence (both current and preserved previous evidence)
        db("delete from requirement_evidence where requirement_id=?", rid)
        for prev_ev in item.get("previous") or []:
            db(
                "insert into requirement_evidence(id, project_id, requirement_id, source_message_id, source_key, quote, start_offset, end_offset, is_current, created_at) "
                "values(?,?,?,?,?,?,?,?,?,?)",
                str(uuid4()),
                pid,
                rid,
                source_id_map.get(prev_ev.get("message", "")),
                prev_ev.get("message", ""),
                prev_ev.get("quote", ""),
                int(prev_ev.get("start", 0)),
                int(prev_ev.get("end", 0)),
                False if pg else 0,
                now_iso,
            )
        cur_ev = item.get("evidence")
        if cur_ev:
            db(
                "insert into requirement_evidence(id, project_id, requirement_id, source_message_id, source_key, quote, start_offset, end_offset, is_current, created_at) "
                "values(?,?,?,?,?,?,?,?,?,?)",
                str(uuid4()),
                pid,
                rid,
                source_id_map.get(cur_ev.get("message", "")),
                cur_ev.get("message", ""),
                cur_ev.get("quote", ""),
                int(cur_ev.get("start", 0)),
                int(cur_ev.get("end", 0)),
                True if pg else 1,
                now_iso,
            )
    # Remove deleted requirement rows no longer in draft
    for erid, ekey in existing_req_rows:
        if ekey not in current_item_keys:
            db("delete from requirements where id=?", erid)

    # 5. Review session projection
    active_review = p.get("review")
    active_review_session_id = None
    if active_review:
        thash = active_review["link"]
        if active_review.get("stale"):
            rstatus = "stale"
        elif active_review.get("submitted"):
            rstatus = "submitted"
        elif active_review.get("expires", 0) <= time.time():
            rstatus = "expired"
        else:
            rstatus = "active"
        snap = active_review.get("draft") or {}
        existing_rs = db(
            "select id from review_sessions where token_hash=?", thash
        ).fetchone()
        if existing_rs:
            active_review_session_id = str(existing_rs[0])
            db(
                "update review_sessions set status=?, stale_reason=?, selected_card_keys=?, submitted_at=case when ?='submitted' and submitted_at is null then ? else submitted_at end, updated_at=? where id=?",
                rstatus,
                active_review.get("stale", ""),
                _json_param(active_review.get("ids") or []),
                rstatus,
                now_iso,
                now_iso,
                active_review_session_id,
            )
        else:
            active_review_session_id = str(uuid4())
            is_delta = bool(active_review.get("is_delta", False))
            db(
                "insert into review_sessions(id, project_id, token_hash, status, stale_reason, selected_card_keys, snapshot_currency, snapshot_budget_minor, snapshot_base_minor, is_delta_review, expires_at, submitted_at, created_by, created_at, updated_at) "
                "values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                active_review_session_id,
                pid,
                thash,
                rstatus,
                active_review.get("stale", ""),
                _json_param(active_review.get("ids") or []),
                snap.get("currency", draft.get("currency", "INR")),
                snap.get("budget"),
                snap.get("base"),
                is_delta if pg else int(is_delta),
                _epoch_to_iso(active_review["expires"]),
                now_iso if rstatus == "submitted" else None,
                owner_email,
                now_iso,
                now_iso,
            )
    else:
        # Mark previously active/stale/submitted sessions that were revoked
        db(
            "update review_sessions set status='revoked', revoked_at=coalesce(revoked_at, ?), updated_at=? "
            "where project_id=? and status in ('active', 'stale')",
            now_iso,
            now_iso,
            pid,
        )

    # 6. Review cards, feature estimates & requirement dependencies
    existing_card_rows = existing_card_rows_cursor.fetchall()
    card_by_key = {row[1]: row for row in existing_card_rows}
    card_id_map: dict[str, str] = {}
    selected_ids = set((active_review or {}).get("ids") or [])
    current_card_keys = set()
    currency = draft.get("currency", "INR")
    for pos, card in enumerate(draft.get("cards") or []):
        ckey = card["id"]
        current_card_keys.add(ckey)
        is_sel = ckey in selected_ids
        existing_c = card_by_key.get(ckey)
        if existing_c:
            cid = str(existing_c[0])
            db(
                "update review_cards set review_session_id=?, requirement_id=?, question=?, reason=?, group_name=?, kind=?, options=?, position=?, is_selected=?, updated_at=? where id=?",
                active_review_session_id if is_sel else None,
                req_id_map.get(card.get("item", "")),
                card["question"],
                card.get("reason", ""),
                card.get("group", "Scope"),
                card.get("kind", "text"),
                _json_param(card.get("options") or []),
                pos,
                is_sel if pg else int(is_sel),
                now_iso,
                cid,
            )
        else:
            cid = str(uuid4())
            db(
                "insert into review_cards(id, project_id, review_session_id, requirement_id, card_key, question, reason, group_name, kind, options, position, is_selected, created_at, updated_at) "
                "values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                cid,
                pid,
                active_review_session_id if is_sel else None,
                req_id_map.get(card.get("item", "")),
                ckey,
                card["question"],
                card.get("reason", ""),
                card.get("group", "Scope"),
                card.get("kind", "text"),
                _json_param(card.get("options") or []),
                pos,
                is_sel if pg else int(is_sel),
                now_iso,
                now_iso,
            )
        card_id_map[ckey] = cid

        # Feature estimate row
        em = est_meta.get(ckey) or {}
        track = str(em.get("parallel_track", "main"))
        priority = int(em.get("priority", 3))
        mandatory = bool(em.get("mandatory", False))
        included = bool(card.get("included", False))
        db(
            "insert into feature_estimates(id, project_id, review_card_id, card_key, currency, additional_cost_minor, effort_person_days, parallel_track, included_in_base, priority, mandatory, created_at, updated_at) "
            "values(?,?,?,?,?,?,?,?,?,?,?,?,?) "
            "on conflict(project_id, card_key) do update set review_card_id=excluded.review_card_id, currency=excluded.currency, additional_cost_minor=excluded.additional_cost_minor, effort_person_days=excluded.effort_person_days, parallel_track=excluded.parallel_track, included_in_base=excluded.included_in_base, priority=excluded.priority, mandatory=excluded.mandatory, updated_at=excluded.updated_at",
            str(uuid4()),
            pid,
            cid,
            ckey,
            currency,
            card.get("price"),
            float(card.get("days", 0)),
            track,
            included if pg else int(included),
            priority,
            mandatory if pg else int(mandatory),
            now_iso,
            now_iso,
        )

    for ecid, eckey in existing_card_rows:
        if eckey not in current_card_keys:
            db("delete from review_cards where id=?", ecid)
            db("delete from feature_estimates where project_id=? and card_key=?", pid, eckey)

    # Dependencies
    db("delete from requirement_dependencies where project_id=?", pid)
    for card in draft.get("cards") or []:
        parent_key = card.get("parent") or ""
        if parent_key and parent_key in card_id_map and parent_key != card["id"]:
            db(
                "insert into requirement_dependencies(id, project_id, parent_card_id, child_card_id, parent_key, child_key, relation_type, created_at) "
                "values(?,?,?,?,?,?,?,?) on conflict(project_id, parent_key, child_key) do nothing",
                str(uuid4()),
                pid,
                card_id_map[parent_key],
                card_id_map[card["id"]],
                parent_key,
                card["id"],
                card.get("relation", "Follow-up"),
                now_iso,
            )

    # 7. Brief versions (append-only; confirmed snapshots never modified in place)
    version_id_map: dict[int, str] = {}
    for v in p.get("versions") or []:
        vnum = int(v["number"])
        existing_v = db(
            "select id, status from brief_versions where project_id=? and version_number=?",
            pid,
            vnum,
        ).fetchone()
        approvals = v.get("approvals") or {}
        dev_conf = approvals.get("Developer")
        cli_conf = approvals.get("Client link")
        if existing_v:
            vid = str(existing_v[0])
            version_id_map[vnum] = vid
            if existing_v[1] != "Confirmed":
                db(
                    "update brief_versions set status=?, approvals=?, developer_confirmed_at=?, client_confirmed_at=? where id=?",
                    v["status"],
                    _json_param(approvals),
                    dev_conf,
                    cli_conf,
                    vid,
                )
        else:
            vid = str(uuid4())
            version_id_map[vnum] = vid
            db(
                "insert into brief_versions(id, project_id, review_session_id, version_number, title, status, requirements_snapshot, deliverables_snapshot, exclusions_snapshot, responsibilities_snapshot, budget_snapshot, timeline_snapshot, acceptance_criteria_snapshot, rows_snapshot, diff_snapshot, source_evidence_snapshot, approvals, developer_confirmed_at, client_confirmed_at, created_at) "
                "values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                vid,
                pid,
                active_review_session_id,
                vnum,
                v.get("title", draft.get("title", "Untitled project")),
                v["status"],
                _json_param(v.get("requirements") or draft.get("items") or []),
                _json_param(v.get("deliverables") or []),
                _json_param(v.get("exclusions") or []),
                _json_param(v.get("responsibilities") or []),
                _json_param(v.get("budget") or {}),
                str(v.get("timeline") or draft.get("timeline") or ""),
                str(v.get("acceptance_criteria") or draft.get("acceptance") or ""),
                _json_param(v.get("rows") or {}),
                _json_param(v.get("diff") or {}),
                _json_param(v.get("sources") or {}),
                _json_param(approvals),
                dev_conf,
                cli_conf,
                v.get("date") or now_iso,
            )

    # 8. Scope change requests
    canonical_map = {
        "Already included": "Already included",
        "Previously excluded": "Previously excluded",
        "New": "New requirement",
        "New requirement": "New requirement",
        "Modified": "Modified requirement",
        "Modified requirement": "Modified requirement",
        "Unclear": "Clarification required",
        "Clarification required": "Clarification required",
    }
    for ch in p.get("changes") or []:
        ckey = ch["id"]
        cstatus = "merged" if ch.get("merged") else ch.get("status", "open")
        cclass = canonical_map.get(
            ch.get("classification") or ch.get("kind", "Unclear"),
            "Clarification required",
        )
        baseline_num = int(ch.get("baseline", 1))
        db(
            "insert into scope_change_requests(id, project_id, baseline_version_id, baseline_version_number, source_message_id, change_key, request_text, prior_reference, classification, status, created_by, created_at, updated_at) "
            "values(?,?,?,?,?,?,?,?,?,?,?,?,?) "
            "on conflict(project_id, change_key) do update set status=excluded.status, updated_at=excluded.updated_at",
            str(uuid4()),
            pid,
            version_id_map.get(baseline_num),
            baseline_num,
            source_id_map.get(ckey),
            ckey,
            ch["text"],
            ch.get("prior", ""),
            cclass,
            cstatus,
            owner_email,
            ch.get("date") or now_iso,
            now_iso,
        )

    # 8b. Project conflicts projection
    try:
        from .budget import build_conflicts
        from .domain import calculate
        from .schemas import Draft

        d_obj = Draft(**draft)
        st = calculate(d_obj)
        active_conflicts = build_conflicts(d_obj, st)
        db("delete from project_conflicts where project_id=?", pid)
        for cf in active_conflicts:
            db(
                "insert into project_conflicts(id, project_id, severity, conflict_type, message, affected_keys, resolved, created_at) "
                "values(?,?,?,?,?,?,?,?)",
                str(uuid4()),
                pid,
                cf["severity"],
                cf["conflict_type"],
                cf["message"],
                _json_param(cf.get("affected_keys") or []),
                False if pg else 0,
                now_iso,
            )
    except Exception:
        pass

    # 9. Sync latest activity_log entry and idempotency_key
    history = p.get("history") or []
    if history:
        latest = history[-1]
        existing_act = db(
            "select count(*) from activity_logs where project_id=? and rev=?",
            pid,
            int(latest.get("rev", p["rev"])),
        ).fetchone()[0]
        if existing_act == 0:
            db(
                "insert into activity_logs(id, project_id, actor, action, rev, entity_type, entity_id, summary, estimate_minor, currency, metadata, created_at) "
                "values(?,?,?,?,?,?,?,?,?,?,?,?)",
                str(uuid4()),
                pid,
                latest.get("actor", "Developer"),
                latest.get("action", "update"),
                int(latest.get("rev", p["rev"])),
                "project",
                str(latest.get("id") or ""),
                str(latest.get("question") or latest.get("value") or "")[:500],
                latest.get("estimate"),
                latest.get("currency"),
                _json_param({"version": latest.get("version", 0)}),
                latest.get("date") or now_iso,
            )
    keys = p.get("keys") or []
    if keys:
        last_key = keys[-1]
        last_action = history[-1]["action"] if history else "create"
        db(
            "insert into idempotency_keys(project_id, idempotency_key, action, response_rev, created_at) "
            "values(?,?,?,?,?) on conflict(project_id, idempotency_key) do nothing",
            pid,
            last_key,
            last_action,
            int(p["rev"]),
            now_iso,
        )


def record_client_decision(
    db,
    project_id: str,
    review_session_token_hash: str | None,
    card_key: str,
    decision_value: str,
    actor: str,
    idempotency_key: str | None = None,
    is_undone: bool = False,
):
    """Append an immutable client_decisions audit row and update current flag."""
    pg = is_postgres()
    now_iso = _now_iso()
    rs_id = None
    if review_session_token_hash:
        row = db(
            "select id from review_sessions where token_hash=?",
            review_session_token_hash,
        ).fetchone()
        if row:
            rs_id = str(row[0])
    rc_id = None
    rc_row = db(
        "select id from review_cards where project_id=? and card_key=?",
        project_id,
        card_key,
    ).fetchone()
    if rc_row:
        rc_id = str(rc_row[0])
    seq_row = db(
        "select coalesce(max(sequence_no), 0) from client_decisions where project_id=? and card_key=?",
        project_id,
        card_key,
    ).fetchone()
    seq = int(seq_row[0]) + 1
    db(
        "update client_decisions set is_current=? where project_id=? and card_key=?",
        False if pg else 0,
        project_id,
        card_key,
    )
    db(
        "insert into client_decisions(id, project_id, review_session_id, review_card_id, card_key, decision_value, sequence_no, is_current, is_undone, idempotency_key, actor, created_at) "
        "values(?,?,?,?,?,?,?,?,?,?,?,?)",
        str(uuid4()),
        project_id,
        rs_id,
        rc_id,
        card_key,
        decision_value,
        seq,
        (not is_undone) if pg else int(not is_undone),
        is_undone if pg else int(is_undone),
        idempotency_key,
        actor,
        now_iso,
    )


def save(db, p):
    if is_postgres():
        draft = p.get("draft") or {}
        vs = p.get("versions") or []
        status = vs[-1]["status"] if vs else "Draft"
        db(
            "insert into projects(id, owner, body, rev, updated, title, client_name, overview, timeline, acceptance_criteria, currency, stated_budget_minor, base_estimate_minor, agreed_amount_minor, status, archived) "
            "values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
            "on conflict(id) do update set body=excluded.body, rev=excluded.rev, updated=excluded.updated, title=excluded.title, client_name=excluded.client_name, overview=excluded.overview, timeline=excluded.timeline, acceptance_criteria=excluded.acceptance_criteria, currency=excluded.currency, stated_budget_minor=excluded.stated_budget_minor, base_estimate_minor=excluded.base_estimate_minor, agreed_amount_minor=excluded.agreed_amount_minor, status=excluded.status, archived=excluded.archived",
            p["id"],
            p["owner"],
            json.dumps(p),
            p["rev"],
            p["updated"],
            draft.get("title", "Untitled project"),
            draft.get("client", ""),
            draft.get("overview", ""),
            draft.get("timeline", ""),
            draft.get("acceptance", ""),
            draft.get("currency", "INR"),
            draft.get("budget"),
            draft.get("base"),
            draft.get("agreed"),
            status,
            bool(p.get("archived", False)),
        )
    else:
        db(
            "insert into projects(id, owner, body, rev, updated) values(?,?,?,?,?) "
            "on conflict(id) do update set body=excluded.body, rev=excluded.rev, updated=excluded.updated",
            p["id"],
            p["owner"],
            json.dumps(p),
            p["rev"],
            p["updated"],
        )
    # Batch independent writes between reads without changing commit boundaries.
    with db.pipeline():
        sync_project_relations(db, p)
