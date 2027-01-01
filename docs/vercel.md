# Deploy BriefReady on Vercel

## Private judging before public launch

1. Start with the clean manual upload below. Run the login and link commands only. Choose a new project with no Git auto-deployments and keep the repository root as the service root.
2. Before deploying, open the project in Vercel → Settings → [Deployment Protection](https://vercel.com/docs/deployment-protection). Enable Vercel Authentication for **All Deployments** and save. Leave protection exceptions empty. If unavailable, stop and verify your team settings before deploying.
3. In Environment Variables select **Preview**. Configure DATABASE_URL, SUPABASE_URL, SUPABASE_SERVER_SECRET and GROQ_API_KEY using the instructions below. Optional realtime settings are listed below too. Keep Vercel system variables enabled. Never upload local environment files. Use synthetic data. Guest access expires after seven days or sign-out, but saved rows are retained.
4. Run the deploy command without the production flag. Check the protected deployment as its owner. Confirm that /health reports PostgreSQL storage and configured analysis. Verify that a fresh private browser cannot open the plain deployment URL or /api/v1/me without Vercel authorization.
5. Open Deployments → the preview → Share → Anyone with the link. Copy the [shareable link](https://vercel.com/docs/deployment-protection/methods-to-bypass-deployment-protection/sharable-links) and test in another fresh browser. Anyone holding this link can enter, including anyone it gets forwarded to. Share directly with judges and revoke after testing. For identity-restricted access, use named invitations and expect authentication.
6. Judges can choose Try an example → Analyse request → Review as guest → select questions → Create private link. Save project also starts a guest workspace automatically. For a second browser, first open the Vercel shareable link, then the BriefReady client link on the same host in that browser. Each browser profile shares one workspace. Use separate profiles for independent tests.
7. Keep protection enabled until public release is approved. Configure Production variables separately. A preview test does not validate production credentials.

## Automatic deployments from GitHub

Import `jonvikboi/BriefReady` as **one** Vercel project when ready to deploy. Import can start a build immediately. For a new project, wait until the production branch contains the root [vercel.json](../vercel.json). The feature branch can be tested as a preview in a connected project before merge. A push made before connection may need a new deployment from that commit.

| Setting | Value |
| --- | --- |
| Root Directory | Repository root (`./`) |
| Framework Preset | Automatic service detection, leave project overrides off |
| Install, Build, Output and Development overrides | All off |
| Node.js | 22.x |
| Production branch | `main` |
| Preview deployments | Enable non-production branches including `feature/team-budget-workspace` |
| Ignored Build Step | Automatic |
| System environment variables | Automatically expose, enabled |

The web service runs `npm ci --include-workspace-root` and `npm run build` in `apps/web` using the root npm workspace lockfile and tracked `packages/contracts/api.ts`. Keep access to the full checkout enabled. The API service uses `apps/api/hosted.py` with `hosted:app`, Python 3.13 and its pinned requirements. Neither service needs a generated folder. The local Next proxy remains active outside Vercel.

For a local check, install Node 22 and Python 3.13, create and activate a virtual environment, then run from the repository root with development servers stopped.

```powershell
npm.cmd ci
python -m pip install -r apps/api/requirements.txt
python scripts/check_vercel.py
python -m pytest apps/api -q
npm.cmd test
npm.cmd run build --workspace @briefready/web
```

## Optional manual upload

Run `python scripts/prepare_vercel.py` and extract the new `BriefReady-Vercel.zip` into an empty directory. Use the folder containing `vercel.json`, `apps` and `packages`. The generated folder and ZIP are ignored by Git. Use this path only for a manual deployment.

### CLI steps

1. With Node.js 22 installed, open PowerShell in the prepared folder.
2. Run the following commands. Choose your Vercel account and create a new project named `briefready` or link the intended existing project. Use `./` as the root and keep the default build settings.

   ```powershell
   npx.cmd vercel@latest login
   npx.cmd vercel@latest link
   npx.cmd vercel@latest deploy
   ```

## Verify either deployment

Use sample briefs. Open the returned URL with `/swipe` appended and try a card on a phone and a laptop. Then open the homepage and analyze a sample request. Unsaved drafts disappear on refresh. Saved guest projects persist in the same browser during the session.

Check `/health` for JSON with `"auth":"guest"`. Sign-in, saving, and client reviews are disabled until all three server settings below are present. The interface may still offer those actions.

[Vercel Services](https://vercel.com/docs/services) is in beta. The included configuration routes `/api/*` and `/health` to FastAPI and other requests to Next.js. Leave the framework, build command and output directory on automatic. Keep system environment variables enabled. Do not set API_ORIGIN or DB_PATH. The browser uses the default relative path `/api/v1`.

## Enable accounts, saved projects and client reviews

1. Create a fresh Supabase project. In its SQL editor, run the following repository files once in order. Stop if any script fails.
   - [001_briefready.sql](../supabase/migrations/001_briefready.sql)
   - [002_normalized_backend_schema.sql](../supabase/migrations/002_normalized_backend_schema.sql)
   - [003_rls_policies_and_realtime.sql](../supabase/migrations/003_rls_policies_and_realtime.sql)
2. Enable email and password sign-in under Supabase Authentication. Set Site URL to your stable HTTPS domain and allow the intended callback URLs. Include `{{ .Token }}` in the password recovery email for code entry.
3. In Vercel, open the project's **Settings → Environment Variables**. Set these server values for Production. Use a separate test database and Auth project for Preview, or leave previews in guest mode.

   | Name | Value |
   | --- | --- |
   | `DATABASE_URL` | Supabase Connect → Session pooler URI on port 5432. URL-encode the password and require TLS with `?sslmode=require`. Use a server role with access to application tables under RLS. |
   | `SUPABASE_URL` | Project URL such as `https://PROJECT_REF.supabase.co` |
   | `SUPABASE_SERVER_SECRET` | Supabase server secret from API Keys |

   Keep credentials out of source files, the ZIP and all NEXT_PUBLIC variables. For a custom domain, set `APP_ORIGIN` to its exact HTTPS origin without a trailing slash. Separate multiple origins with commas. Vercel deployment and branch URLs are read from system variables. If writes return 403, check the actual browser origin against these values.

4. Optional settings include `GROQ_API_KEY` for assisted analysis and the pair `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` for realtime refresh. With these omitted, BriefReady uses rules and polling.
5. With Git connected, merge the reviewed branch into `main` when ready to publish. For manual uploads only, run `npx.cmd vercel@latest deploy --prod` from the linked folder. Redeploy after changing environment variables.
6. Check `/health` and `/api/v1/me`. Health reports configuration only. Register, confirm your email, sign in, save a sample project and reload. Open a review link in another browser, swipe, submit and verify the owner sees the response. Revoke the link and confirm access expires. Before accepting public traffic, configure shared rate limits because the API's built-in limits apply per instance.

## Rebuild a manual ZIP after editing the repository

Run `python scripts/prepare_vercel.py` at the repository root with Python 3.13. Each run replaces the ZIP. If `vercel-ready` already exists it stays unchanged. Extract the new ZIP into an empty directory, run `npx.cmd vercel@latest link` there and select the existing project before deploying. Local SQLite data is excluded.

See [Vercel FastAPI](https://vercel.com/docs/frameworks/backend/fastapi) and [Supabase connection options](https://supabase.com/docs/guides/database/connecting-to-postgres) for runtime and connection details.
