# BriefReady Full-Stack Integration Guide

This guide describes how the Next.js frontend (`apps/web`), FastAPI backend (`apps/api`), AI analysis engine (`domain.py` / `provider.py`), and Supabase services integrate end to end.

---

## 1. Local Development Stack

Run both services from the repository root so Next.js proxies `/api/v1/*` cleanly to FastAPI on the same origin:

1. **Terminal 1 — FastAPI Backend (`http://127.0.0.1:8000`)**
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8000 --no-access-log
   ```
2. **Terminal 2 — Next.js Frontend (`http://127.0.0.1:3000`)**
   ```powershell
   node node_modules/next/dist/bin/next dev apps/web --webpack -H 127.0.0.1 -p 3000
   ```

Ensure `APP_ORIGIN` in `.env` includes `http://localhost:3000,http://127.0.0.1:3000` (exact scheme + host + port, no trailing slash) and `API_ORIGIN=http://127.0.0.1:8000`.

---

## 2. Contract Synchronization Workflow

Whenever Pydantic schemas or FastAPI routes change:

```powershell
$env:Path="$PWD\.venv\Scripts;$env:Path"
npm run contracts
npm run typecheck
npm run lint
npm test
```

CI (`.github/workflows/check.yml`) verifies `npm run contracts && git diff --exit-code packages/contracts`, guaranteeing the TypeScript frontend types never drift from the Python API.

---

## 3. Supabase Integration Checklist (Cloud Staging / Production)

1. Provision a dedicated Supabase project (never share local and hosted auth user tables in the same DB).
2. Apply migrations `001_briefready.sql`, `002_normalized_backend_schema.sql`, and `003_rls_policies_and_realtime.sql` in order.
3. Configure backend secrets in the API host (Render / Fly / Railway / Docker):
   - `DATABASE_URL` (PostgreSQL URI with `?sslmode=require`)
   - `SUPABASE_URL`
   - `SUPABASE_SERVER_SECRET`
   - `GROQ_API_KEY` (optional)
   - `APP_ORIGIN=https://<your-vercel-domain>`
4. Configure frontend variables in Vercel:
   - `API_ORIGIN=https://<your-api-domain>`
   - `NEXT_PUBLIC_API_BASE_URL=/api/v1`
   - `NEXT_PUBLIC_SUPABASE_URL=https://<ref>.supabase.co`
   - `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=<anon-publishable-key-only>`
5. **Security Verification Before Go-Live:**
   - Confirm `anon` role receives permission denied when attempting direct REST/PostgREST reads against `projects`, `source_messages`, `review_sessions`, or `profiles`.
   - Confirm `authenticated` users can only read projects where they exist in `project_members`.
   - Confirm `GET /health` reports `storage: "postgresql"` and `auth: "supabase"`.
   - Confirm HTTPS is active so `br` cookies set `Secure` automatically.
   - Verify a two-browser smoke test across developer dashboard and `/review/{token}` client portal.

---

## 4. Known Cloud Configuration Limitations

- Live Supabase Cloud, live Groq API, and Vercel/Render deployments were **not** executed during this local session because no cloud credentials were provided.
- All local SQLite persistence, relational projections, cascade deletions, RBAC isolation, token expiration/revocation, concurrency locking, OR-Tools CP-SAT optimization, SSE reconnection, polling fallback, and mocked Supabase GoTrue JWT verification are covered by automated pytest tests.
- Rate limiting is currently process-local in memory (`hits` dict in `apps/api/main.py`). Multi-instance production deployments should move rate limiting and SSE fan-out behind a shared store (such as Redis) alongside trusted reverse-proxy `X-Forwarded-For` handling.
