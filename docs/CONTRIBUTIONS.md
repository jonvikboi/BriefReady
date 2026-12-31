# BriefReady Contributors & Workflow Attribution

**Team:** 141 coders  
**Institution:** CHRIST University  
**Development Model:** Sequential four-member hackathon workflow

---

## Contributor 1 — Initial Foundation, AI Requirement Engine & Workspace UI

- **Contributor:** Ankit Pai N (`Ankitpaiii`)
- **Branch / Base Commit:** `feature/briefready-workspace` (`8a363dd`)
- **Delivered Scope:**
  - Conservative English requirement extraction (`apps/api/app/domain.py`), domain question library (`apps/api/app/knowledge.py`), Groq extraction adapter with quote verification (`apps/api/app/provider.py`), and 100-case synthetic evaluation harness (`evals/run.py`).
  - Next.js App Router workspace, editorial paper theme, source highlighting, interactive review builder, mobile client card portal, local QR generation, print/Markdown export, and Playwright E2E/layout/accessibility suite.
  - Baseline FastAPI server, SQLite persistence, and `supabase/migrations/001_briefready.sql`.

*(Note: `origin/feature/briefready` also contains a standalone prototype contributed by PRAJWAL V L.)*

---

## Contributor 2 — Backend Architecture, Database Migrations, Auth/RBAC, Realtime & Feasibility Engine

- **Contributor:** Joshua Jose (`jonvikboi`)
- **Branch:** `feature/backend`
- **Delivered Scope:**
  - **Database Architecture (`supabase/migrations/002_normalized_backend_schema.sql`, `003_rls_policies_and_realtime.sql`):** Normalized UUID-keyed relational schema covering all 18 domain entities (`profiles`, `projects`, `project_members`, `source_messages`, `project_analyses`, `requirements`, `requirement_evidence`, `requirement_dependencies`, `review_sessions`, `review_cards`, `client_decisions`, `feature_estimates`, `project_conflicts`, `discussions`, `discussion_messages`, `meeting_proposals`, `brief_versions`, `scope_change_requests`, `activity_logs`, plus `idempotency_keys`), integer minor-unit currency constraints, immutability triggers (`source_messages` and confirmed `brief_versions`), Row-Level Security policies, and Supabase Realtime configuration.
  - **Authentication, Profile & RBAC (`apps/api/app/storage.py`, `apps/api/app/deps.py`):** Sign up/in/out, session restoration, password reset with session revocation, developer profile CRUD, cookie + Bearer token + Supabase GoTrue JWT verification, and multi-user project RBAC (`owner`, `editor`, `viewer`).
  - **Budget, Parallel Timeline & Google OR-Tools CP-SAT (`apps/api/app/budget.py`, `apps/api/app/optimizer.py`):** Deterministic minor-unit pricing breakdown, parallel-track critical-path effort estimation, structured conflict classification, readiness scoring, and isolated Google OR-Tools CP-SAT constraint optimization with explicit infeasibility explanations.
  - **Collaboration, Versioning, Scope Changes & Realtime (`apps/api/app/collaboration.py`, `apps/api/app/services.py`, `apps/api/app/realtime.py`, `apps/api/app/routes_extended.py`, `apps/api/main.py`):** Requirement-anchored discussions with internal-only notes and resolution states, meeting proposals with auto-generated agendas and two-party provisional outcome confirmation, immutable confirmed brief snapshots, 5-category scope change analysis, changed-decisions-only delta review links, private brief export without sharing, authenticated SSE streaming with `Last-Event-ID` reconnection recovery, and revision-aware polling fallback.
  - **Automated Testing & Documentation (`apps/api/test_backend_comprehensive.py`, `docs/*`):** Comprehensive backend test suite covering auth, RBAC, expiry/revocation, idempotency, concurrency, OR-Tools CP-SAT, versioning, scope changes, realtime SSE/polling, security controls, and schema cascade integrity, plus OpenAPI contract synchronization and integration documentation.

---

## Upcoming Contributors (Sequential Handoff)

- **Frontend & Full-Stack Integration:** Ankit Pai N — see [frontend-integration.md](frontend-integration.md) and [api-contracts.md](api-contracts.md).
- **QA, Evaluation & Release Readiness:** Final verification against hosted Supabase/Groq staging and presentation demo.
