# BriefReady implementation log

Started from the supplied master brief in an otherwise empty workspace. The plan was to finish a temporary draft first, then evidence, persistence, client decisions, approval and release checks.

- Built the editorial composer, manual and limited analysis, source spans, keyboard editing, copy fallback, Markdown and print.
- Added Groq adapter, schema validation, rule extraction, pricing, ranked questions and dependency filtering.
- Added local accounts, recovery codes, project queue, SQLite, PostgreSQL migration and optional Supabase integrations.
- Connected private invitations, local QR, preview, client cards, estimate recomputation, undo, discussion, meetings, frozen versions, acknowledgements and later messages.
- Tested and refined layout, keyboard access, recovery and stale proposals. Corrected the portfolio context false positive and header landmark found during evaluation.

## Verified locally

Windows, Python 3.11.9, Node 24.11.0, installed Chrome. README has repeatable commands.

| Check | Result |
| --- | --- |
| python -m pytest apps/api -q | 8 passed. TestClient reports an httpx deprecation warning. |
| npm run contracts | OpenAPI and TypeScript generated |
| npm run lint and npm run typecheck | Passed |
| npm test | 2 passed. Vitest reports a config loader warning. |
| npm run build | Default and isolated production builds passed |
| npm run e2e | 4 passed against isolated production build in 22.6 s |
| python -m evals.run | 80 synthetic development inputs, no provider use, no failures. Exact-title precision, recall and evidence validity each 1.0 on these templates after tuning. Median roughly 0.15 ms for rules only. |

The browser journey used separate developer and client contexts. It exercised source navigation, account creation, draft save, review creation, pricing, offline retry, undo and defer, session restore, submission, discussion, recording decisions, print media, PDF generation, Markdown, both approvals, later exclusion comparison, price staleness and revocation. Other tests covered recovery codes, manual drafting, keyboard cancellation and unavailable clipboard access. Automated axe checks covered the entry, review builder and client card. Inspected entry, analysis and client screenshots at 360, 390, 768, 1024, 1366 and 1440 pixels, plus narrow and landscape entry and card views. See docs/screens. The browser tests do not establish full WCAG conformance.

## Remaining validation

No live Groq, Supabase, Docker, hosted CI, Vercel or participant pilot run. The 20 held-out fixtures are reserved. Real-device gesture testing, extended zoom and high-volume concurrency remain unverified. The next release task is to apply the migration in an isolated hosted project and verify RLS, auth recovery, realtime delivery and provider availability with authorised test data. See docs/operations.md for choices and limitations.

## Homepage redesign

Added locally hosted landscape art, word selection and a three-step walkthrough with an interactive example estimate. Production build, lint and TypeScript passed. All five Playwright tests passed in 48 seconds, including the new wide-screen example and accessibility check. Reviewed desktop and mobile screenshots in docs/screens.

## Workspace theme

Extended the homepage artwork, paper surfaces and typography through all remaining screens. The full six-test Playwright suite passed, including the two-party approval journey, interior layouts at 320, 390 and 1440 pixels, a long title, accessibility checks and print background suppression. TypeScript, lint and production build succeeded. No domain, API or storage changes.
