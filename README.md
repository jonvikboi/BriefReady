# BriefReady by 141 coders

BriefReady turns a client message into a traceable scope draft. A developer can share a short review, see the price change as a client answers and request two acknowledgements of a frozen version.

[Original brief](BriefReady_Master_Prompt.md) · [Verification log](PROGRESS.md) · [Design, privacy and release](docs/operations.md) · [Evaluation and pilot](docs/evaluation.md)

![Entry screen](docs/screens/entry-1366.png)

## Run on Windows

Use Node 24, npm and Python 3.11 or 3.12. Run from the repository root. Local use needs no cloud account. For a fresh checkout, install once in PowerShell.

```powershell
npm ci
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r apps/api/requirements.txt
```

Start the API in one terminal.

```powershell
.\.venv\Scripts\python.exe -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Start the web app in another.

```powershell
node node_modules/next/dist/bin/next dev apps/web --webpack -H 127.0.0.1 -p 3000
```

Open [BriefReady](http://127.0.0.1:3000). [Health](http://127.0.0.1:8000/health) and [interactive API](http://127.0.0.1:8000/docs) are available locally. Use a consistent hostname. Local review links work on the same computer. A phone needs a reachable HTTPS deployment. For production mode run `npm run build` and `npm start` instead of dev. On macOS or Linux use the virtual environment's bin/python.

## Five-minute demonstration

1. Choose **Try an example**, then **Analyse request**. Choose **Online payments**, check the highlighted words and return. Edit project details and copy the checklist and questions. A temporary draft disappears on refresh.
2. Choose **Sign in to save or share**, create an account and keep the recovery code private. Select **Continue** and explicitly **Save project**.
3. Open **Review**. Set the base estimate to 18000 and save. Add a binary question called **Add order tracking?** with the explanation “Customers could check where their order is after dispatch.” Enter 3000 and 3 person-days. Add a separate courier question as a follow-up to tracking if desired.
4. Select only those cards. Try the preview. Create a private link and open it in a separate browser profile. Check ₹18,000 → ₹21,000 and the ₹1,000 overage. Include, undo and decide later. Submit answers. The client can discuss without an account.
5. In **Analysis**, record the actual resolutions in Decisions. On a narrow screen choose Questions. For the demo exclude tracking, then resolve the other applicable questions. Send from **Brief**, inspect the full proposed scope and confirm the same version from each browser.
6. In **History** compare “Please add a mobile app.” against the confirmed exclusion. Adding a proposal changes the working draft and preserves the approved text.

## Checks

The web tests expect installed Chrome on Windows. Run from a fresh PowerShell session. The test build and database are separate from the application.

```powershell
$env:Path="$PWD\.venv\Scripts;$env:Path"
python -m pytest apps/api -q
npm run contracts
npm run typecheck
npm run lint
npm test
$env:BR_DIST=".e2e-next"
$env:API_ORIGIN="http://127.0.0.1:8200"
npm run build
npm run e2e
Remove-Item Env:BR_DIST
Remove-Item Env:API_ORIGIN
python -m evals.run
```

See [the OpenAPI snapshot](packages/contracts/openapi.json) and [generated web models](packages/contracts/api.ts). Integration tests exercise concrete action names and revision conflicts. The hosted workflow installs Chromium. CI itself requires a repository host.

![Client estimate](docs/screens/client.png)

## Public demo

[Try BriefReady on ChatGPT Sites](https://briefready-141.dampturtle256.chatgpt.site). The standalone demo in [sites/briefready](sites/briefready) runs in the browser and includes a tour of the full app. Accounts and live reviews use the full application described above. After npm ci at the repository root, rebuild the demo with the following command.

    npx vite build sites/briefready
