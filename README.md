# BriefReady

Turn a client message into a project brief both sides can review. BriefReady separates requested features from suggestions, records the client's decisions and keeps a history of what each side approved.

**[Open BriefReady](https://briefready-omega-olive.vercel.app)** · [Practice a client review](https://briefready-omega-olive.vercel.app/swipe) · [Run locally](#run-locally) · [Technical documentation](#technical-documentation)

Built by **141 coders** at **CHRIST University**.

![BriefReady homepage with an online store request ready to generate features](docs/screens/tour/request.png)

## Try it without an account

Choose **Try an example** or paste the request below. Select **Generate Features**, review the list, then choose **Create Shareable Link**. Open the link in a private browser window to play the client while keeping the developer dashboard visible.

> I need an e-commerce website where customers can browse products, add items to their cart, make payments and track their orders.

Guest access lasts up to seven days in the same browser. Use **Sign in to save permanently** before the guest workspace expires. Anyone with a review link can respond, so share it only with the intended client. Use sample data for demos and remove sensitive details before sending text for AI analysis.

## From request to reviewed scope

### 1. Separate requests from recommendations

The client asked for a catalogue, cart, payments and order tracking. BriefReady selects those four features and lists recommendations separately. In this walkthrough, the developer also selects user authentication and adds a custom wishlist for the client to consider.

![Suggested features with the four requested items selected and recommendations listed separately](docs/screens/tour/features.png)

### 2. Review one feature at a time

The client can swipe or use the buttons to include, exclude, discuss or defer a feature. They can undo a choice and check the complete list before submitting. The developer sees progress as the client answers.

| Client review | Developer dashboard |
|:---:|:---:|
| <img src="docs/screens/tour/client.png" width="295" alt="Mobile review card asking the client whether to include a wishlist"> | <img src="docs/screens/tour/dashboard.png" width="390" alt="Developer dashboard showing five accepted features and one rejected feature"> |

[See the full mobile answer review](docs/screens/tour/answers.png)

### 3. Check the final summary

The client kept all four requested features and accepted user authentication. They excluded the wishlist. The developer can now open **View Final Project Summary** to check the scope, export a brief or send a version for approval.

![Project summary showing the five included features and the wishlist under excluded features](docs/screens/tour/summary.png)

**Submitting answers and approving a version are separate steps.** Each side acknowledges the same version. Later changes can be reviewed against that baseline without rewriting the earlier agreement.

*Screenshots captured in Chrome from the local application at commit [7670e6b](https://github.com/jonvikboi/BriefReady/commit/7670e6b25943b3d561e570cb05b3f65f7e4ff4ac) using a sample project and separate developer and client sessions.*

## Working with a project

| Workspace | What you can do |
| --- | --- |
| Analysis | Select a source-backed requirement to highlight the client's exact words. Edit details or record a clarification. |
| Review | Set the base estimate, price optional features and preview the client's choices. An ₹18,000 base plus ₹3,000 tracking exceeds a ₹20,000 budget by ₹1,000. |
| Budget | Compare alternatives under a spending limit. Mark essential features and rank optional ones without changing the client's answers. |
| Discussion | Keep internal notes separate from client conversations, propose meeting times and record outcomes. |
| Brief and History | Export a checklist or brief, compare revisions and send only changed decisions for review. |
| Team | Assign editor or viewer access by email. Both roles can see internal project data. Use a review link for clients. |

## Run locally

Use Node.js 24, npm and Python 3.11–3.13. From a fresh checkout on Windows, run these commands in PowerShell.

```powershell
npm.cmd ci
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps/api/requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
npm.cmd run local
```

Open [the web app](http://127.0.0.1:3000), [API health check](http://127.0.0.1:8000/health) or [interactive API docs](http://127.0.0.1:8000/docs). Press Ctrl+C to stop both services.

### Configuration

Local development supports SQLite and rule-based extraction without cloud credentials. Local accounts do not verify email ownership. Use synthetic data and trusted test accounts.

| Capability | Configuration |
| --- | --- |
| Assisted extraction | Set `GROQ_API_KEY` in the root `.env`. Manual mode skips AI processing. |
| Hosted storage and authentication | Set `DATABASE_URL`, `SUPABASE_URL` and `SUPABASE_SERVER_SECRET` on the server. |
| Realtime refresh | Set `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` in `apps/web/.env.local`. Polling is available as a fallback. |

For a **fresh Supabase database**, apply [001](supabase/migrations/001_briefready.sql) → [002](supabase/migrations/002_normalized_backend_schema.sql) → [003](supabase/migrations/003_rls_policies_and_realtime.sql) → [004](supabase/migrations/004_guest_workspaces.sql) in order. Migration 004 adds guest workspaces and ownership transfer. Apply only missing migrations to existing installations.

Keep server credentials out of Git and browser variables. See [Vercel deployment](docs/vercel.md) for hosted configuration.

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

## Technical documentation

- **Engineering** · [Architecture](docs/architecture.md) · [API contracts](docs/api-contracts.md) · [Backend setup](docs/backend-setup.md) · [Frontend integration](docs/frontend-integration.md) · [Integration guide](docs/integration-guide.md)
- **Operations** · [Deployment](docs/vercel.md) · [Operations guide](docs/operations.md) · [Evaluation](docs/evaluation.md) · [Verification log](PROGRESS.md)
- **Project** · [Contributors](docs/CONTRIBUTIONS.md) · [AI disclosure](docs/AI-DISCLOSURE.md) · [Original brief](BriefReady_Master_Prompt.md)

The [standalone browser demo](sites/briefready) is a separate tour. Use the full application for saved projects and live reviews. To rebuild the standalone tour after installing dependencies, run `npx vite build sites/briefready`.
