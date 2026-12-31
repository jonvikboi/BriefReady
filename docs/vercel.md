# Deploy BriefReady on Vercel

Use the prepared `vercel-ready` directory or extract `BriefReady-Vercel.zip` into an empty directory. Run the commands below in the folder containing `vercel.json`, `frontend` and `backend`. This is a manual deployment. GitHub pushes will not update this package.

## Try the swipe deck first

1. With Node.js 22 installed, open PowerShell in the prepared folder.
2. Run the following commands. Choose your Vercel account and create a new project named `briefready` or link the intended existing project. Use `./` as the root and keep the default build settings.

   ```powershell
   npx.cmd vercel@latest login
   npx.cmd vercel@latest link
   npx.cmd vercel@latest deploy
   ```

3. Treat the first deployment as potentially public. Use sample briefs. Open the returned URL with `/swipe` appended and try a card on a phone and a laptop. Then open the homepage and analyze a sample request. Guest work disappears on refresh.
4. Check `/health` for JSON with `"auth":"guest"`. Sign-in, saving, and client reviews are disabled until all three server settings below are present. The interface may still offer those actions.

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
5. From the linked folder, run `npx.cmd vercel@latest deploy --prod` when ready to publish. Redeploy after changing environment variables.
6. Check `/health` and `/api/v1/me`. Health reports configuration only. Register, confirm your email, sign in, save a sample project and reload. Open a review link in another browser, swipe, submit and verify the owner sees the response. Revoke the link and confirm access expires. Before accepting public traffic, configure shared rate limits because the API's built-in limits apply per instance.

## Rebuild after editing the repository

Run `python scripts/prepare_vercel.py` at the repository root with Python 3.13. Each run replaces the ZIP. If `vercel-ready` already exists it stays unchanged. Extract the new ZIP into an empty directory, run `npx.cmd vercel@latest link` there and select the existing project before deploying. Local SQLite data is excluded.

See [Vercel FastAPI](https://vercel.com/docs/frameworks/backend/fastapi) and [Supabase connection options](https://supabase.com/docs/guides/database/connecting-to-postgres) for runtime and connection details.
