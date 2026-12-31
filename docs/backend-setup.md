# BriefReady Backend Setup Guide

This guide covers local development (zero cloud dependencies), Supabase PostgreSQL + Auth + Realtime configuration, SQL migrations, and verification commands.

---

## 1. Prerequisites

- **Python:** 3.11, 3.12, or 3.13
- **Node.js:** 24.x and `npm` (for contract type generation and the Next.js frontend)
- **Optional Cloud Services:** Supabase project (PostgreSQL 15+, GoTrue Auth, Realtime) and Groq API key

---

## 2. Local Quickstart (SQLite + Local Auth — Zero Cloud Account Needed)

Run from the repository root:

```powershell
# 1. Create and populate Python virtual environment
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps/api/requirements.txt

# 2. Copy environment template
Copy-Item .env.example .env

# 3. Start FastAPI backend on port 8000
.\.venv\Scripts\python.exe -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

On macOS / Linux:

```bash
python3 -m venv .venv
.venv/bin/pip install -r apps/api/requirements.txt
cp .env.example .env
.venv/bin/python -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Verify the server:
- Health endpoint: `http://127.0.0.1:8000/health`
- Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`

In local mode, SQLite creates `briefready.db` (configurable via `DB_PATH`) with `PRAGMA foreign_keys=ON`, `BEGIN IMMEDIATE` write locking, and all 18 normalized relational tables synchronized automatically inside every transaction.

---

## 3. Supabase Cloud / Local Supabase Setup

### Step A: Apply SQL Migrations in Order

Run the version-controlled SQL migrations in `supabase/migrations/` sequentially in the Supabase SQL Editor or via `psql` / Supabase CLI:

1. `supabase/migrations/001_briefready.sql` — baseline core tables (`profiles`, `sessions`, `projects`, `links`, `guests`, `memberships`) and initial project trigger.
2. `supabase/migrations/002_normalized_backend_schema.sql` — UUID-keyed normalized schema (`project_members`, `source_messages`, `project_analyses`, `requirements`, `requirement_evidence`, `requirement_dependencies`, `review_sessions`, `review_cards`, `feature_estimates`, `client_decisions`, `project_conflicts`, `discussions`, `discussion_messages`, `meeting_proposals`, `brief_versions`, `scope_change_requests`, `activity_logs`, `idempotency_keys`), minor-unit currency checks, indexes, and immutability triggers.
3. `supabase/migrations/003_rls_policies_and_realtime.sql` — Row-Level Security (RLS) policies for `authenticated` project members, full `anon` lockdown, column-level credential hiding, safe `project_activity()` broadcast trigger, and `supabase_realtime` publication registration.

```bash
# Example using psql against a dedicated staging/dev database (NEVER run blindly on production)
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/migrations/001_briefready.sql
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/migrations/002_normalized_backend_schema.sql
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/migrations/003_rls_policies_and_realtime.sql
```

### Step B: Configure Environment Variables (`.env`)

| Variable | Scope | Purpose |
|---|---|---|
| `DATABASE_URL` | Backend only | PostgreSQL connection string with TLS (`?sslmode=require`) |
| `SUPABASE_URL` | Backend only | Supabase project URL (`https://<ref>.supabase.co`) |
| `SUPABASE_SERVER_SECRET` | Backend only | Supabase server/service key for GoTrue Auth endpoints (never expose to frontend) |
| `SUPABASE_SERVICE_ROLE_KEY` | Backend only | Optional alias fallback if `SUPABASE_SERVER_SECRET` is unset |
| `GROQ_API_KEY` | Backend only | Enables Groq assisted requirement extraction (optional; falls back to Limited Analysis) |
| `GROQ_PRIMARY_MODEL` | Backend only | Default `openai/gpt-oss-120b` |
| `GROQ_FALLBACK_MODEL` | Backend only | Default `openai/gpt-oss-20b` |
| `DB_PATH` | Backend only | SQLite path when `DATABASE_URL` is unset (default `briefready.db`) |
| `APP_ORIGIN` | Backend only | Comma-separated allowed browser origins for CORS (no trailing slash) |
| `NEXT_PUBLIC_SUPABASE_URL` | Frontend | Public Supabase URL for Realtime broadcast subscription |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | Frontend | Public anon/publishable key only (NEVER service role key) |
| `NEXT_PUBLIC_API_BASE_URL` | Frontend | Default `/api/v1` (proxied via Next.js rewrites to `API_ORIGIN`) |
| `API_ORIGIN` | Frontend server | Reachable FastAPI origin for Next.js rewrites (default `http://127.0.0.1:8000`) |

### Step C: Supabase Auth Email Template Note

When using Supabase Auth password recovery (`POST /api/v1/auth/recover`), configure the Supabase **Reset Password** email template to include `{{ .Token }}` so the user can submit the numeric recovery code to `POST /api/v1/auth/reset`.

---

## 4. Verification Commands

```powershell
# Run full backend pytest suite (unit, workflow, security, RBAC, concurrency, OR-Tools CP-SAT, SSE)
.\.venv\Scripts\python.exe -m pytest apps/api -v

# Run deterministic extraction evaluation harness (80 development fixtures)
.\.venv\Scripts\python.exe -m evals.run

# Regenerate OpenAPI JSON + TypeScript contract definitions
.\.venv\Scripts\python.exe -m apps.api.contract
npm run contracts
```

---

## 5. Docker Container Build (Optional)

```powershell
docker build -f apps/api/Dockerfile -t briefready-api .
docker run --env-file .env -p 127.0.0.1:8000:8000 briefready-api
```

Note: Use PostgreSQL (`DATABASE_URL`) rather than ephemeral container SQLite for persistent deployments.
