# BriefReady by 141 coders

BriefReady turns a messy client message into a traceable scope draft. A developer can extract requirements linked to exact client quotes, share a short private review link, watch pricing and timeline feasibility update in real time as the client answers, and lock two-party acknowledgement on immutable brief versions.

**Team:** 141 coders · **Institution:** CHRIST University

[Original brief](BriefReady_Master_Prompt.md) · [Architecture](docs/architecture.md) · [API Contracts](docs/api-contracts.md) · [Backend Setup](docs/backend-setup.md) · [Frontend Integration](docs/frontend-integration.md) · [Full-Stack Integration](docs/integration-guide.md) · [Contributors](docs/CONTRIBUTIONS.md) · [AI Disclosure](docs/AI-DISCLOSURE.md) · [Operations](docs/operations.md) · [Evaluation](docs/evaluation.md) · [Verification log](PROGRESS.md)

![Entry screen](docs/screens/entry-1366.png)

## Key Backend & Platform Capabilities

- **Normalized Relational Schema & Supabase Migrations (`supabase/migrations/001`–`003`):** UUID primary keys, foreign keys, integer minor currency units (no floating-point money), immutability triggers for source messages and confirmed brief versions, Row-Level Security (RLS) policies, and Supabase Realtime support. Works locally with SQLite (`BEGIN IMMEDIATE`, `PRAGMA foreign_keys=ON`) with zero cloud account required.
- **Authentication, Profiles & Multi-User Project RBAC:** Supabase Auth (GoTrue) integration + local scrypt fallback with HttpOnly cookies, Bearer tokens, session restoration, password reset with session revocation, developer profile management, and `owner` / `editor` / `viewer` project memberships.
- **Private Client Review Links (`/review/{token}`):** 256-bit cryptographically random tokens stored only as SHA-256 hashes, configurable expiration (days or hours), immediate revocation, per-IP rate limiting, strict data minimization (no internal notes, unselected cards, or unrelated projects), answer modification, resume, undo, and idempotent duplicate protection.
- **Deterministic Budget, Parallel Timeline & Google OR-Tools CP-SAT:** Exact minor-unit pricing calculations (e.g., INR 20,000 budget, INR 18,000 base, +INR 3,000 tracking → INR 21,000 revised estimate & INR 1,000 overrun without auto-approving price), parallel-track critical-path effort estimation, and an isolated Google OR-Tools CP-SAT priority-within-budget recommender with explicit infeasibility conflict explanations.
- **Real-Time Collaboration & Recovery:** Authenticated Server-Sent Events (`GET /api/v1/projects/{pid}/events`) with `Last-Event-ID` / `since_rev` catch-up, Supabase Realtime refresh broadcasts, and revision-aware polling fallback (`GET /api/v1/projects/{pid}/dashboard?since_rev=...`).
- **Discussions, Meetings, Immutable Versions & Delta Scope Reviews:** Requirement-anchored discussions (with `internal_only` notes and resolution), meeting slot proposals, auto-generated agendas from unresolved items, provisional meeting outcomes requiring two-party confirmation, critical conflict blocking on version creation, 5-category scope change classification, and changed-decisions-only delta review links.

## Run on Windows

Use Node 24, npm, and Python 3.11–3.13. Run from the repository root. Local use needs no cloud account. For a fresh checkout, install once in PowerShell:

```powershell
npm ci
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps/api/requirements.txt
Copy-Item .env.example .env
```

Run `npm run local` to start both services. Open [BriefReady](http://127.0.0.1:3000) and press Ctrl+C in the terminal to stop. Alternatively, start the FastAPI backend in one terminal:

```powershell
.\.venv\Scripts\python.exe -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Start the Next.js web app in another:

```powershell
node node_modules/next/dist/bin/next dev apps/web --webpack -H 127.0.0.1 -p 3000
```

Open [BriefReady](http://127.0.0.1:3000). [Health](http://127.0.0.1:8000/health) and [interactive API docs](http://127.0.0.1:8000/docs) are available locally. See [docs/backend-setup.md](docs/backend-setup.md) for Supabase PostgreSQL migration instructions (`001` → `002` → `003`) and environment variable configuration.

## Working with saved projects

* **Settings** lets you save your name, organization, time zone and bio.
* **Team** lets an owner grant, change or remove access by email. Editors can manage reviews. Viewers can read and export the brief. Both roles can access internal project data. No email is sent. Local authentication does not verify email ownership, so use trusted local accounts and synthetic data.
* **Budget** compares binary options after you set a base estimate in Review. Enter a limit, mark required features and set priorities from 1 to 5. Results are advisory and do not change answers or terms.
* **History** compares a later message with the last confirmed scope. Expand **Review this change only**, check the wording, enter cost and effort, and create a private link. This replaces the previous invitation and preserves earlier versions. Only send the link after checking the question. The client sees the proposed change, budget and estimate. Submitting a preference leaves joint approval for a separate step.

## Five-Minute Demonstration

Open [the practice deck](http://127.0.0.1:3000/swipe) to try three example decisions on a phone-sized screen or laptop. The practice deck stays in memory and does not create a project.

On a yes/no review card, swipe or drag right to include and left to exclude. Release after the label appears. Drag the centre grip up to discuss or down to decide later. With the card focused, use the left and right arrow keys. Every choice also has a button. Undo remains available until submission.

1. Choose **Try an example**, then **Analyse request**. Choose **Online payments**, check the highlighted words and return. Edit project details and copy the checklist and questions (works without sharing with a client).
2. Choose **Sign in to save or share**, create an account and keep the recovery code private. Select **Continue** and explicitly **Save project**.
3. Open **Review**. Set the base estimate to 18000 and save. Add a binary question called **Add order tracking?** with the explanation “Customers could check where their order is after dispatch.” Enter 3000 and 3 person-days. Add a separate courier question as a follow-up to tracking if desired.
4. Select only those cards. Try the preview. Create a private link and open it in a separate browser profile. Check ₹18,000 → ₹21,000 and the ₹1,000 overage. Include, undo and decide later. Submit answers. The client can discuss without an account.
5. In **Analysis**, record the actual resolutions in Decisions. For the demo exclude tracking, then resolve the other applicable questions. Send from **Brief**, inspect the full proposed scope and confirm the same version from each browser.
6. In **History**, compare “Please add a mobile app.” against the confirmed exclusion. Adding a proposal or generating a delta review changes only the working draft while preserving the approved version intact.

## Verification & Checks

Run from a fresh PowerShell session at the repository root:

```powershell
$env:Path="$PWD\.venv\Scripts;$env:Path"
python -m pytest apps/api -v
python -m evals.run
npm run contracts
npm run typecheck
npm run lint
npm test
```

For full browser E2E checks (requires installed Chrome on Windows):

```powershell
$env:BR_DIST=".e2e-next"
$env:API_ORIGIN="http://127.0.0.1:8200"
npm run build
npm run e2e
Remove-Item Env:BR_DIST
Remove-Item Env:API_ORIGIN
```

See [the OpenAPI snapshot](packages/contracts/openapi.json) and [generated web models](packages/contracts/api.ts).

![Client estimate](docs/screens/client.png)

## Public demo

[Try BriefReady on ChatGPT Sites](https://briefready-141.dampturtle256.chatgpt.site). The standalone demo in [sites/briefready](sites/briefready) runs in the browser and includes a tour of the full app. Accounts and live reviews use the full application described above. After npm ci at the repository root, rebuild the demo with the following command.

    npx vite build sites/briefready
