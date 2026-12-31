# BriefReady

141 coders · CHRIST University

Turn a client message into a project brief both sides can review. Start with **Online store** on the home screen or paste a request. No account or API key is needed for the core workflow.

## Start locally

Windows ZIP users can extract the full folder, install Python 3.12, and double-click **Start.cmd**. The first run downloads Python packages. Open http://127.0.0.1:8000 and keep the terminal open. The ZIP includes a compiled frontend. A fresh Git checkout also needs Node.js 22 and npm.

For macOS or Linux, run these commands in the project directory. Skip the npm command if using the prebuilt ZIP without changes.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
(cd web && npm ci && npm run build)
python -m uvicorn server:app --port 8000
```

After changing web/app, rebuild the frontend and restart the server. The API and static UI run on the same origin. Running Next alone will leave the API disconnected.

## A five-minute walkthrough

1. Choose the Online store example and analyse it. Check the original request alongside each quoted item. Filter ambiguous words, exclusions and missing answers. Correct the draft or add a decision. Review every quote, especially negations.
2. Set the base estimate to ₹18,000 and the Order tracking add-on to ₹3,000. Keep the ₹20,000 budget. Add effort and a feasibility note if relevant. Copy the prioritised questions if the client prefers chat.
3. Create a 24-hour review link and open it in a private window. Links to localhost only work on this computer. For another device, host the app at a reachable HTTPS address and create the link there.
4. Use Summary to find tracking. Swipe or select Yes. Check the ₹21,000 estimate and ₹1,000 overrun. Undo and choose No. The estimate falls to ₹18,000 and dependent questions disappear. Each batch contains up to ten cards. Use Discuss or Later to flag open decisions. Revisit the summary before submitting.
5. Use Discussion to propose a meeting or record a change. Confirm text and date answers, settle conflicts, then submit and approve from each side. Copy the brief or use browser print to save a PDF. Start a revision to change approved scope. Prior approved versions remain available.
6. For marketplace testing, register a client and post a non-sensitive request. In two other browser profiles, register separate developer accounts. Pass hides a request until restored or reloaded. Only one developer can accept it. The client can release the assignment before the first approval. Private links and marketplace listings serve different audiences.

## Architecture and settings

Next.js, TypeScript and React export static assets. Lucide supplies icons and qrcode.react draws sharing codes. FastAPI serves these assets and handles analysis, cookies, access checks and project state. SQLAlchemy stores a project document with an integer revision. A conditional SQL update reserves an unassigned listing. Stale writes return a conflict. The UI polls for changes every few seconds. Price suggestions rank groups of optional add-ons by priority and cost without changing the client's selections.

Copy .env.example to .env to customise the server. Keep it outside version control.

- Local English rules run by default. When GROQ_API_KEY is configured and the user opts in, the server sends the entered text to Groq for additional suggestions. Model names are configurable. Suggestions require matching source quotes and stay separate from confirmed scope. A matching quote cannot establish that the interpretation is correct. Failed requests fall back to local analysis.
- SQLite creates briefready.db in the working directory. Back up the file and restrict access. For PostgreSQL use DATABASE_URL with the postgresql+psycopg driver and permission to create the briefready_private schema. Tables initialise on startup. There is no automated migration between databases.
- For Docker, run `docker build -t briefready .` then `docker run --rm -p 127.0.0.1:8000:8000 -v briefready-data:/data briefready`. For hosting, terminate HTTPS at a trusted proxy, set SECURE_COOKIE=1, configure persistent storage and protect API endpoints with shared rate limits. Set PORT if required.

## Privacy and limitations

Guest access depends on a browser cookie. Keep important exports. Accounts use Argon2 password hashing. There is no email verification or password recovery. Anyone holding an active review link can act as the reviewer, including approving scope. Revoke links when finished. Approval records are workflow markers and do not verify identity. Listings expose the entered request to marketplace visitors. Remove confidential information before posting. Shared notes and discussion are visible to reviewers. Contact redaction may miss personal information.

The parser can miss uncommon features, languages, dates and context. Check the original before sharing. Estimates use whole currency units and manually entered effort. Meeting proposals are messages without calendar delivery. The app needs independent security, accessibility and load testing before handling sensitive production work.

## Verification and disclosure

Run `python -m pytest -q` from the root. Tests use synthetic requests and an isolated SQLite file. They cover extraction, budgets, revoked links, invalid edits, role separation, client choices, approval snapshots and competing claims. To repeat the Chromium walkthrough, start a disposable local instance and run the following in web.

```sh
npm install --no-save --package-lock=false playwright
npx playwright install chromium
node smoke.cjs
```

The script creates a guest project and writes screenshots. BR_URL overrides the local URL. CHROME_PATH selects an existing Chromium executable. The local build and automated tests do not establish usability with real clients. A useful pilot would compare time, missed decisions and correction rates for the same requests in chat and BriefReady.

OpenAI Codex generated implementation code, documentation and automated tests from the team's product description. The Git history reflects this assistance. Record each human participant's actual work separately. Live Groq, hosted PostgreSQL, Windows launchers and Docker deployment require verification in their target environments.

## Publishing the bundled source

The ZIP includes BriefReady.bundle with the original commits. On Windows, install Git, configure your Git identity and use Publish.cmd with an account authorised to push to jonvikboi/BriefReady. It clones into a temporary directory, imports the bundled commits and attempts a normal merge on feature/briefready. It stops on an existing branch or merge conflict. It never force-pushes. Review the branch before merging. Edits made in the extracted directory are excluded. To work directly from the original history use `git clone -b feature/briefready BriefReady.bundle BriefReady-work` and set the remote URL before pushing.
