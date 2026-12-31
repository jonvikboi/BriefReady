# BriefReady System Architecture

**Team:** 141 coders · **Institution:** CHRIST University  
**Backend & Data Architecture:** Joshua Jose

This document extends the initial foundation in [operations.md](operations.md) with the normalized relational database architecture, RBAC authorization model, private client review security layer, deterministic budget & parallel timeline engine, isolated Google OR-Tools CP-SAT optimizer, real-time collaboration pipeline, and immutable scope versioning.

---

## 1. High-Level System Architecture

```mermaid
flowchart LR
    subgraph ClientSide["Browser Clients"]
        DEV["Developer Workspace (Next.js App Router)"]
        CLI["Anonymous Client Portal (/review/{token})"]
    end

    subgraph API["FastAPI Backend (/api/v1)"]
        MW["Security Middleware (CORS, Origin, JSON, Size, Rate Limits)"]
        AUTH["Auth & RBAC Dependencies (deps.py / storage.py)"]
        AI["Existing AI Engine (domain.py, knowledge.py, provider.py)"]
        BIZ["Workflow, Budget, Timeline & Versioning (services.py, budget.py, collaboration.py)"]
        OPT["Isolated CP-SAT Optimizer (optimizer.py / Google OR-Tools)"]
        RT["Realtime Event Broker + SSE (/events) & Polling (/dashboard)"]
    end

    subgraph Storage["Persistence & Cloud Services"]
        PG["Supabase PostgreSQL (Migrations 001 -> 003, RLS, Triggers)"]
        SQLITE["Local SQLite Fallback (BEGIN IMMEDIATE, Foreign Keys ON)"]
        SUPA["Supabase Auth (GoTrue) & Supabase Realtime"]
        GROQ["Groq Inference API (Optional, Bounded Fallback)"]
    end

    DEV -->|HttpOnly Cookie / Bearer + SSE| MW
    CLI -->|Scoped Review Bearer Session| MW
    MW --> AUTH
    AUTH --> BIZ
    BIZ --> AI
    AI -.->|Optional| GROQ
    BIZ --> OPT
    BIZ --> PG
    BIZ --> SQLITE
    BIZ -->|After Commit| RT
    PG -.->|Refresh Broadcast| SUPA
    SUPA -.->|Invalidate Signal| DEV
    RT -->|SSE / Polling Fallback| DEV
```

---

## 2. Database Architecture & Migrations

Version-controlled SQL migrations live in `supabase/migrations/` and run sequentially:

1. `001_briefready.sql`: Baseline tables (`profiles`, `sessions`, `projects`, `links`, `guests`, `memberships`) and initial project activity trigger.
2. `002_normalized_backend_schema.sql`: Extends `profiles` and `projects` with UUID identifiers, profile metadata, and integer minor-unit financial columns, and introduces all normalized relational domain tables with UUID primary keys, foreign keys (`ON DELETE CASCADE` / `SET NULL`), strict `CHECK` constraints, `TIMESTAMPTZ` audit timestamps, indexes, and immutability triggers:
   - **Identity & Access:** `profiles`, `project_members` (`owner`, `editor`, `viewer`), `idempotency_keys`
   - **Sources & AI Runs:** `source_messages` (immutable via `prevent_source_message_mutation` trigger), `project_analyses`
   - **Requirements & Traceability:** `requirements`, `requirement_evidence` (preserves both current and historical quotes), `requirement_dependencies` (`Prerequisite`, `Follow-up`, `Alternative`, `Incompatible`)
   - **Reviews & Pricing:** `review_sessions` (stores SHA-256 `token_hash` only), `review_cards`, `feature_estimates` (`BIGINT` minor currency units + `NUMERIC(8,2)` effort + `parallel_track` + `priority` + `mandatory`), `client_decisions` (append-only decision history with undo audit), `project_conflicts`
   - **Collaboration & Meetings:** `discussions` (supports `internal_only` notes and `open`/`resolved` status), `discussion_messages`, `meeting_proposals` (proposed slots, timezone, auto-generated agenda, provisional vs confirmed outcomes)
   - **Versioning & Scope Changes:** `brief_versions` (immutable confirmed snapshots enforced by `prevent_confirmed_version_mutation` trigger), `scope_change_requests` (5 canonical classifications + delta review link), `activity_logs`
3. `003_rls_policies_and_realtime.sql`: Enables PostgreSQL Row-Level Security (RLS) across every domain table, revokes direct `anon` access, restricts `authenticated` queries via `public.has_project_role(project_id, roles)` and column-level grants (hiding credential hashes and `token_hash`), upgrades `public.project_activity()` safely for both Supabase Realtime and vanilla PostgreSQL, and registers collaboration tables in `supabase_realtime`.

### Transactional Integrity & Money Representation

- **No floating-point money:** All monetary columns (`stated_budget_minor`, `base_estimate_minor`, `agreed_amount_minor`, `additional_cost_minor`) are stored as non-negative 64-bit integers in minor units (e.g., INR 20,000 = `2000000` paise) paired with an explicit `currency` code (`INR`, `USD`, `EUR`, `GBP`).
- **Atomic writes:** SQLite runs `PRAGMA foreign_keys=ON` with `BEGIN IMMEDIATE`; PostgreSQL uses `SELECT ... FOR UPDATE` row locks on the project record.
- **Optimistic concurrency & idempotency:** Every mutation requires `rev` (current revision) and `key` (idempotency key). Mismatched revisions return `409 Conflict` with the latest authoritative view; exact key retries replay safely without duplicating decisions or double-charging extras.

---

## 3. Authentication & Authorisation Model

- **Dual-mode authentication (`apps/api/app/storage.py`, `apps/api/app/deps.py`):**
  - **Supabase Auth mode** (when `SUPABASE_URL` + `SUPABASE_SERVER_SECRET` are set): proxies sign-up, password sign-in, recovery emails, and password resets to GoTrue, and verifies incoming `Authorization: Bearer <jwt>` tokens against `/auth/v1/user`.
  - **Local mode** (zero cloud config required): salted `scrypt` password hashing, single-use hashed recovery codes, 24-hour HttpOnly `br` cookies (`SameSite=Lax`, `Secure` on HTTPS), and Bearer token support.
  - Password reset immediately invalidates all prior sessions for that email.
- **Role-Based Project Access (`project_members`):**
  - `owner`: full read/write, member invitations/removals, archive, and permanent project deletion.
  - `editor`: read/write requirements, estimates, reviews, discussions, meetings, versions, and scope changes.
  - `viewer`: read-only access to project details, dashboard summary, brief export, discussions, meetings, and versions.
- **Private Client Review Isolation:**
  - Links use 256-bit cryptographically random tokens (`secrets.token_urlsafe(32)`). Only `SHA-256(token)` is persisted.
  - Exchanging a link yields a scoped guest Bearer session stored in `guests`.
  - Public responses minimize data: no other projects, no owner metadata, no raw source messages, no unselected cards, and no `internal_only` discussions.
  - Revocation deletes all guest sessions immediately and returns `410 Gone`.

---

## 4. Budget, Parallel Timeline & OR-Tools CP-SAT Engine

- **Deterministic Financial Engine (`apps/api/app/budget.py`):**
  - Integrates directly with `domain.calculate(draft)` to evaluate active dependency graphs, base + unique active priced extras, base-included zero-cost items, unpriced warnings, budget differences, and overruns.
  - Never marks a revised estimate as `agreed_amount_minor` automatically.
- **Parallel-Aware Effort Scheduling (`compute_timeline`):**
  - Separates additive `total_person_days` from `estimated_elapsed_days`.
  - Computes a topological schedule across developer-defined `parallel_track` lanes (e.g., `frontend`, `backend`, `design`) while respecting `Prerequisite` / `Follow-up` finish-before-start edges.
- **Isolated Google OR-Tools CP-SAT Optimizer (`apps/api/app/optimizer.py`):**
  - Exposed via `POST /api/v1/projects/{pid}/optimize` as an **advisory-only** recommendation service.
  - Maximizes developer-defined feature priorities (1–5) within a budget ceiling while enforcing mandatory features, prerequisite closure, exclusions, and incompatibilities.
  - When constraints are infeasible, explains every exact root conflict (e.g., base cost exceeds budget, mandatory features + prerequisites exceed budget by exact minor amount, mandatory exclusion contradiction, or mandatory incompatibility) instead of silently dropping mandatory requirements.

---

## 5. Real-Time Collaboration & Recovery

- **Database as Source of Truth:** All live dashboard payloads are built from committed database state after `save(db, p)` completes.
- **Three Complementary Delivery Mechanisms:**
  1. **Authenticated Server-Sent Events (`GET /api/v1/projects/{pid}/events`):** Streams live `DashboardSummaryOut` updates via `apps/api/app/realtime.py` whenever a client answers, undoes, submits, posts a message, confirms a meeting outcome, or confirms a version. Supports `Last-Event-ID` and `?since_rev=` for instant catch-up on reconnect or browser refresh.
  2. **Supabase Realtime Broadcast:** PostgreSQL trigger broadcasts minimal `{rev, updated}` refresh signals (zero PII or prices) on `brief-{project_id}` so browser subscribers refetch authorized state.
  3. **Polling Fallback (`GET /api/v1/projects/{pid}/dashboard?since_rev=<rev>`):** Returns `{changed: bool, summary}` so dashboards work reliably even when SSE or WebSockets are unavailable.

---

## 6. Immutable Versioning & Scope Change Detection

- **Critical Conflict Blocking:** Version creation (`POST /api/v1/projects/{pid}/versions`) returns `409 Conflict` if any applicable decision is pending, any selected extra is unpriced, or any critical conflict exists (budget overrun without agreed revision, exclusion contradiction, incompatible features).
- **Immutable Snapshots:** Every confirmed `brief_versions` entry freezes `requirements`, `deliverables`, `exclusions`, `responsibilities`, `budget`, `timeline`, `effort_summary`, `acceptance_criteria`, `rows`, `diff`, `approvals`, and timestamps. Editing a confirmed project never mutates Version `N`; it moves the working project back to `Draft` requiring fresh two-party confirmation of Version `N+1`.
- **Scope Change Comparison & Delta Reviews:** Compares new client requests against the latest confirmed version into five canonical classes (`Already included`, `Previously excluded`, `New requirement`, `Modified requirement`, `Clarification required`), optionally enriched by the existing AI analyzer, and generates a focused delta review link (`POST /api/v1/projects/{pid}/reviews/delta`) containing only the changed decision cards.
