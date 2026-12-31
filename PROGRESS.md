# BriefReady implementation log

## Master brief follow-up plan

Resume from the working draft and two-party journey. Check evidence and money extraction, isolate client snapshots, align preview with live decisions, and connect change-only reviews. Then run the local evaluation, release checks and responsive screenshot review. Keep future marketplace work outside this release.

### Decisions and verification

- Reused the existing visual theme, guest analysis and local database. The practice deck uses synthetic options, stays in component memory and never creates a workspace record. Live reviews and the preview share the card component.
- Added phone and mouse drag cues, keyboard choices, a vertical grip and reduced-motion controls. Kept typed responses for nonbinary decisions. A client decision remains a preference until the separate version acknowledgement.
- Changed the client version payload to an explicit list of fields. Nested evidence and edit history remain private. History can now open one proposed change for review without sharing the original exclusion quote or rewriting the baseline.
- Fixed dependent answer pruning and preview undo. A partial estimate can identify an overrun but cannot establish that the scope fits. Added tests for ambiguous budgets, private versions, duplicate acknowledgements and new-review pricing.
- Ran `python -m pytest apps/api -q` with 23 passes and one Starlette deprecation warning. Regenerated the API contract via `npm run contracts`. The 80 synthetic development inputs passed the rules evaluation. No paid provider calls, participant studies or live cloud writes were performed.
- The browser journey caught a keyboard-inaccessible activity pane in History. Added keyboard focus and confirmed the extended two-party journey passed. The screenshot checks include the desktop, mobile and landscape price card.
- Passed `npm run build`, `npm run lint`, `npm run typecheck` and `npm test` (3 unit tests). The standalone type check was repeated after the development server regenerated its route files. The full browser run passed 9 tests. After adding the practice page and moving the buttons into the shared card, `npm run e2e -- swipe.spec.ts tools.spec.ts journey.spec.ts` passed all 5 targeted tests, including touch emulation, keyboard, mouse, both grip directions and replay. See [phone](docs/screens/swipe-phone.png) and [desktop drag](docs/screens/swipe-desktop.png).
- Next task: validate the 28% drag threshold and scrolling on physical iOS and Android phones. Local Chrome touch emulation cannot establish real-device usability. The 20 reserved evaluation cases and participant pilot remain untouched.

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
