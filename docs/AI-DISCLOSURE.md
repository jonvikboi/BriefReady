# AI Assistance & Third-Party Disclosure

**Project:** BriefReady by 141 coders (CHRIST University)

---

## 1. AI Development Assistance

- Portions of the initial application foundation (workspace UI, baseline API, synthetic evaluation fixtures, and homepage mountain artwork `apps/web/public/ridge.webp`) were built with AI coding assistance (Codex) from the team's `BriefReady_Master_Prompt.md` specification.
- Portions of the backend expansion on branch `feature/backend` (SQL migrations `002`–`003`, FastAPI routes, RBAC/storage extensions, budget & OR-Tools CP-SAT integration, automated pytest tests, and technical documentation) were authored with AI engineering assistance (Google Antigravity) under Joshua Jose's direction and verified locally via automated test execution.
- No fabricated user research, participant pilot results, or unrun live cloud tests are claimed anywhere in the codebase or documentation.

---

## 2. Runtime AI Usage & Safeguards

- **External LLM Provider (Optional):** Groq API (`groq` Python SDK), configured via `GROQ_API_KEY`, `GROQ_PRIMARY_MODEL` (`openai/gpt-oss-120b`), and `GROQ_FALLBACK_MODEL` (`openai/gpt-oss-20b`).
- **Graceful Degradation:** Without `GROQ_API_KEY` or during provider outage, BriefReady executes deterministic rule-based extraction (`Limited analysis`) or pure manual authoring (`Manual`), with zero blocking errors.
- **Anti-Hallucination & Untrusted Input Boundaries:**
  - Client messages are treated as untrusted data; prompt injection cannot grant permissions, set prices, or approve scope.
  - Every LLM claim is validated by Pydantic and verified against exact verbatim spans in the immutable source message (`apps/api/app/provider.py`); unmatched quotes cannot become `Confirmed` deliverables.
  - All pricing, dependency graph evaluation, conflict detection, readiness ratios, and Google OR-Tools CP-SAT recommendations run deterministically in Python with zero LLM calls.

---

## 3. Third-Party Open-Source Components

### Backend (`apps/api/requirements.txt`)
- **FastAPI** & **Starlette** & **Uvicorn** — ASGI API framework and HTTP server
- **Pydantic** — strict schema validation and OpenAPI generation
- **psycopg[binary]** — PostgreSQL database driver
- **httpx** — HTTP client for optional Supabase GoTrue Auth requests and FastAPI testing
- **groq** — optional Groq LLM API client
- **Google OR-Tools (`ortools`)** — Apache-2.0 CP-SAT constraint solver for isolated advisory budget/priority scope recommendations
- **python-dotenv** — local `.env` configuration loader
- **pytest** — automated backend test runner

### Frontend (`package.json`)
- **Next.js**, **React**, **TypeScript**, **Tailwind CSS**
- **@supabase/supabase-js** — optional Supabase Realtime refresh broadcast client
- **@radix-ui/react-dialog**, **lucide-react**, **motion**, **qrcode.react**
- **@fontsource-variable/dm-sans**, **@fontsource-variable/newsreader** — locally bundled font licenses
- **openapi-typescript**, **vitest**, **@playwright/test**, **@axe-core/playwright**, **eslint**
