# BriefReady | Master build prompt

**Project** · BriefReady by 141 coders  
**Use** · Give this entire file to a coding assistant in the project repository. It is a single implementation brief for the whole product. Start at §1. Keep the file available across sessions.

## 1. Build directive

Act as the product designer, full-stack engineer and QA owner for BriefReady. Build a working, responsive web application in the current repository. Own the whole user journey, including persistence, visual design, error recovery and tests. Deliver running software and evidence that it works. Keep the work organised by product capability.

Start by reading repository instructions and inspecting the working tree, existing designs, package managers, environment examples, database migrations and tests. Preserve working code, conventions, uncommitted user work and authentic history. If starting empty, use the structure in §8. Write a short implementation plan and proceed immediately through the slices in §11. Work within the event's permitted build window. If the session is explicitly planning-only, keep it to planning. Keep a short progress log in the repository with completed slices, verified commands and the next concrete task. On later runs, resume from verified state.

Make ordinary design and implementation decisions using this file. Record consequential assumptions. When a service or secret is unavailable, implement the integration, run the relevant local tests and keep developing the independent paths. Never request credentials in chat. Ask only for a genuinely blocking decision. Do not publish, send messages to clients, spend money or change production data without authorisation.

**Product promise** · A freelancer can paste a client message and immediately answer three questions. What did the client actually ask for? What still needs an answer? What will change if we say yes?

**First usable result** · A person with one messy request can get a sourced draft, correct it, copy a deliverables checklist and send prioritised questions through their own chat app. This path must work without inviting a client, creating a marketplace listing or obtaining joint approval.

**Signature interaction** · Select a requirement and see exactly where it came from. Ask the client about a proposed addition. Let them see its cost before answering. Show the updated draft on the developer's screen and retain the record of what changed.

## 2. One scenario that must work from start to finish

Use this text in **Try an example** and in a reproducible acceptance test. Never prepopulate a real user's workspace with sample projects.

> I need a modern clothing e-commerce website like Myntra with online payments. My budget is ₹20,000. I need it quickly. I will provide the product photos. Don't include a mobile application.

| Information | Correct treatment |
|---|---|
| Clothing e-commerce website, online payments | Explicit requests. Show the exact source words when selected. |
| ₹20,000 | Stated budget. Whether it is a hard ceiling is unresolved. |
| “modern”, “like Myntra”, “quickly” | Three ambiguities. Ask what the comparison means and which date matters. |
| “I will provide the product photos.” | Client responsibility. Delivery date remains open. |
| “Don't include a mobile application.” | Explicit exclusion, including the negation in the quote. |
| Page count, acceptance criteria, content beyond photos, hosting | Open decisions where relevant. No invented page list or platform. |
| Order tracking | Absent. It can only enter this example as a separately labelled proposal. |

1. Paste the text and choose **Analyse request**. Select **Online payments**. Highlight the corresponding phrase in the original and provide **Back to requirement**.
2. Edit the draft. Copy the checklist and questions separately. The most useful questions for this scenario include “Which features of Myntra do you need for launch?”, “What date do you need the shop live, and is that fixed?” and “What must work for you to approve the first version?”
3. In the developer workspace, enter a base estimate of ₹18,000. Propose order tracking at an additional ₹3,000 and three days of effort. These are manual entries. Never infer them from the message.
4. Send only selected decisions to a preview. Generate a private link and QR code. Open it in a second browser context with no developer account.
5. Show **Add order tracking?** Explain “Customers could check where their order is after dispatch.” Show ₹18,000 → ₹21,000, additional effort, and “₹1,000 above the budget you shared.” Display this before the client chooses.
6. Choose **Include**. The developer sees the provisional estimate change to ₹21,000. Surface the budget difference without treating it as consent to spend more. Choose **Undo**, then **Defer**. Restore ₹18,000, hide now-irrelevant courier questions and retain tracking under outstanding decisions.
7. Review the summary, correct earlier answers, discuss the open budget or delivery terms and submit responses. Keep approval separate. Resolve the remaining scope decisions, then confirm the same revision from both sides.
8. In a later message ask for a mobile app. Show the exact earlier exclusion and propose a change. The approved document must remain intact.

## 3. Visual direction

**A light editorial workspace for reading and making decisions.** Make it feel like a carefully typeset brief annotated by a colleague. The identity comes from the relationship between a passage of text, a highlighter stroke and the decision in the margin. Keep the actual project content in the foreground. Prefer a compact product surface over a long marketing page.

### Art direction

- Design a small original SVG mark combining an open quotation mark and a check. Pair it with a compact, semibold **BriefReady** wordmark. Use the mark alone at favicon size. Use one consistent Lucide outline icon set, 16–20px with an optically even stroke.
- Use warm white paper, dark blue ink, cobalt actions and a pale yellow source highlight. Reserve green, amber and rust for states. The light theme is the default across public pages, signed-in screens, review links, email-free invites and print. Do not add a second theme until the light experience is complete. Maintain any existing accessible theme preference.
- Use a short serif headline on the entry page and serif text for client quotations. Use a clean sans serif for controls, document editing and financial information. Give selected amounts tabular numerals. Align currencies by their right edge.
- Create one recognisable motif. When a requirement is selected, reveal a flat yellow highlight under its actual words and a matching numbered margin marker by its row. Use the same marker in the brief's source drawer. A source is reachable with keyboard or touch, including when animation is disabled.
- Avoid purple gradients, neon glows, floating orbs, frosted glass, stock photos, emoji navigation, decorative charts, giant pill buttons, repeated feature tiles, nested cards, fake notifications and fabricated social proof. No invented dashboard statistics. No logo carousel. No “AI magic” copy.
- Use complete sentences and plain English. Prefer **Compare changes**, **Copy questions**, **Ask the client**, **Review answers** and **Confirm version 2**. Say “Who will supply the menu prices?” instead of “Resolve content ownership ambiguity”.

### Semantic colour tokens

Define these centrally as CSS custom properties and map component-library tokens to them. Components consume semantic roles. Do not scatter hex literals through pages.

| Role | Foreground or fill | Background or use |
|---|---|---|
| canvas | `#F8F8F5` | Warm page background |
| paper | `#FFFFFF` | Editor, client card, dialog |
| ink | `#192940` | Titles, primary text |
| muted | `#526177` | Secondary text, supporting labels |
| rule | `#DFE4EA` | Decorative dividers only |
| control-border | `#7D899B` | Inputs and essential boundaries on white |
| action | `#FFFFFF` | `#304FCA` fill |
| action-hover | `#FFFFFF` | `#2440A8` fill |
| selection / proposal | `#304FCA` | `#EAF0FF` |
| source highlight | `#192940` | `#FFE69C` |
| confirmed | `#14634B` | `#E1F5EC` |
| unclear / needs discussion | `#824A06` | `#FFF1CF` |
| missing / excluded / deferred | `#4F6076` | `#EEF1F5`, distinct labels and icons |
| conflict / error | `#943B31` | `#FCEBE6` |

Use a visible 3px cobalt focus ring with a 2px white gap. Pair every status colour with an icon and precise text. A missing answer is routine, so avoid turning the whole page red. Distinguish optional choices from errors. Provide clear button hierarchies without nudging the client to accept.

### Responsive typography

Use **DM Sans** for UI and **Newsreader** for display and quotations. Self-host licensed font files or use the framework's local font support, with system sans and Georgia fallbacks. Ensure ₹ renders correctly at all weights. Avoid layout jumps. Set the root to 100% and use rem units. Sizes below are px equivalents at a 16px root. Each pair is size / line height.

| Usage | Wide | Small | Weight and face |
|---|---|---|---|
| Entry headline | 60 / 64 | 38 / 43 | Newsreader 500, −0.025em |
| Page title | 32 / 40 | 26 / 33 | DM Sans 650, −0.025em |
| Decision question | 30 / 37 | 26 / 33 | DM Sans 650 |
| Section heading | 20 / 28 | 19 / 26 | DM Sans 600 |
| Original request | 20 / 31 | 19 / 29 | Newsreader 400 |
| Document and form text | 16 / 25 | 16 / 25 | DM Sans 400 |
| Controls and navigation | 14 / 20 | 15 / 22 | DM Sans 550–600 |
| Table row content | 14 / 22 | 15 / 22 | DM Sans 450 |
| Supporting metadata | 13 / 19 | 13 / 19 | DM Sans 500 |
| Main price | 28 / 34 | 26 / 32 | DM Sans 650, tabular |

Use fluid display sizing such as `clamp(2.375rem, 1.8rem + 2.6vw, 3.75rem)`. Keep interactive input text at least 16px. Use balanced wrapping for short headings, normal wrapping for long labels, and a reading width of 58–72 characters. Reserve uppercase for exceptional short labels. Never truncate prices, evidence or the operative part of a decision.

### Component geometry and motion

- Spacing steps in px equivalents are 4, 8, 12, 16, 20, 24, 32, 40, 48 and 64. Use 16px mobile gutters, 24px tablet and 32–48px desktop. Layout should remain comfortable from 320px through 1920px.
- Controls have 8px corners, paper surfaces 14px, the client decision card 20px. Desktop buttons are 40–44px tall, client actions 48–52px. Give touch controls at least 44px hit areas.
- Separate lists with thin rules and clear alignment. Reserve elevation for menus, dialogs and the draggable decision card. Use short shadows with low opacity. Give each working surface one visually dominant next step. For client decisions, give Include and Exclude equal prominence.
- Use 120–160ms for hover and focus, 180–220ms for panel transitions and under 320ms for a swipe settling into place. All animation must reflect an action. Respect reduced motion, preserve focus and never animate important numbers through false interim totals.
- Use container-aware layouts, a sticky action area where useful, native form semantics, responsive type, progressive disclosure and optimistic UI with visible rollback. Avoid scroll hijacking, gratuitous parallax and delayed entrance animations.

## 4. Screen-by-screen layout

### 4.1 Entry and analysis · `/` and `/projects/new`

Use a 64px top bar with the wordmark left and **Try an example** and **Sign in** right. Keep the page content within 1120px. The first viewport must contain a usable composer. On wide screens use a 7:5 split with a 40px gap. On phones lead with the headline, input and action. Put the preview below the fold.

**Left** · Headline “What did the client actually ask for?” One short sentence explaining that the user can trace every extracted point. A visible **Client request** label, plain multiline text area around 220px tall, paste action, character count, clear button and **Analyse request**. Include a short disclosure about what will go to Groq and a chance to review or redact sensitive text. Place optional project metadata behind **Add project details**.

**Right** · A sample paper fragment with the line “Make it modern and launch quickly.” Selecting “quickly” reveals **Unclear** and “What date do you need it live?” Show “Try this example” to load it intentionally. Label the example. On the signed-in new project page give the composer additional width and omit the marketing copy.

Let a visitor try a temporary analysis and copy results. Apply abuse controls. Offer sign-in when they want to save or share. Preserve the draft through authentication with an explicit save step. Avoid persisting sensitive guest text in public storage or URLs.

### 4.2 Account and dashboard · `/login`, `/register`, `/dashboard`, `/projects`, `/settings`

Use a small centred form for account creation, sign-in and password recovery. Provide meaningful error messages and session recovery. No illustrations are needed.

For saved work, use a 220px left navigation with **Projects**, **Client reviews**, **Discussions** and **Settings**. Use a 64px rail or a drawer when space is tight. The top bar holds the workspace title, search and **New project**. Put the account menu at the bottom of navigation.

Make the dashboard a working project queue. Start with the projects waiting on the developer, then a filterable table of project, client, next decision, last activity and status. Prefer small inline counts over large KPI tiles. Use meaningful next actions such as “Review 2 replies”. On mobile collapse rows into compact lists, moving secondary data into the detail view. New accounts see **Paste your first request** and **Try an example**. Never show fictitious live projects.

### 4.3 Analysis workspace · `/projects/[id]/analysis`

This screen is the visual centrepiece. Collapse app navigation to a rail. Use a project header with breadcrumbs, editable title, saved state, **Copy**, and **Ask the client**. Under it place project navigation for **Analysis**, **Review**, **Discussion**, **Brief** and **History**. Avoid duplicate toolbars.

| Width | Layout |
|---|---|
| 1280px and up | Three columns with 20px gaps. Source 26%, flexible central editor around 49%, decisions around 25% after gaps. Minimums 260 / 420 / 260px. Use the two-pane layout if measured space is tighter. |
| 900–1279px | Source and editor side by side. Open decisions from a labelled button in a focus-managed drawer. |
| Below 900px | One pane with Source, Brief and Questions tabs. A source link opens the exact quote with a return action. Retain scroll and selection per tab. |

- **Source** · Show the original wording and later clarifications as separate dated entries. Preserve line breaks and highlight exact evidence. Show redaction boundaries. A selected phrase and its corresponding row share the same number.
- **Brief** · A calm white document with a title, editable overview, deliverables, exclusions, responsibilities, dates and acceptance criteria. Inline editing, keyboard save/cancel, undo, accessible checkbox labels and a readable saving state. Show a compact filter line for Confirmed, Unclear and Missing, with proposals and exclusions available separately. Clicking text to edit must not trigger a source jump.
- **Decisions** · Lead with the most important outstanding question and why it matters. Show budget versus estimate, conflict explanations, unanswered count and **Copy questions**. Prefer “4 of 7 decisions resolved” to an unexplained percentage. No colour-only gauges.

### 4.4 Prepare review · `/projects/[id]/review`

Use a sortable, selectable question list on the left and a faithful preview of the actual phone component on the right. Share the component and validation rules across preview and real review. Preview responses must never be saved to a client's session.

Allow the developer to add, edit, group and reorder questions, configure estimates, mark inclusions and dependencies, set expiry, preview visible data, create a private link, copy an invitation, generate a QR locally and revoke a link. Display how many decisions remain outside this review. Default to sharing only approved questions and necessary context. Never send anything automatically.

### 4.5 Client portal · `/review/[token]`

Use a standalone mobile-first surface without dashboard chrome. Max content width 480px. Include project name, current progress, a small undo action and a short introduction. Start without sign-up. Avoid time estimates until measured.

- The active card contains a category, one plain-language question, one or two sentences of explanation, optional **Why am I being asked?**, and the impact on the estimate. Price impact always appears before the choice.
- Present **Exclude** and **Include** as equal-sized text-and-icon buttons. **Discuss** and **Decide later** remain visible. On a binary card, support left and right swipes. On the dedicated drag handle, up opens discussion and down defers. Ensure normal vertical scrolling and text input work everywhere else. Use a threshold around 28% of the card or a deliberate velocity with minimum movement. Snap back below threshold. Prevent duplicate taps during save. Never commit while dragging.
- Use radio groups, checkboxes, dates, amounts with currency, short text and reference URLs where binary responses would be misleading. Never force a technical decision into yes/no. Every gesture has a keyboard and button equivalent.
- Use a bottom action area that respects safe areas and the mobile keyboard. Let long content scroll. Provide visible save, retry and restored-session states. Keep controls reachable in landscape and at 200% zoom.
- Finish with an editable summary of Included, Excluded, Deferred and Discuss. Show the revised estimate, unresolved items and any conflicting dependencies. **Submit answers** records preferences. A later **Confirm version** approves a specific scope snapshot. Provide a client view for the proposed brief and its revision number, a way to request changes, and a confirmation receipt that states precisely which version was acknowledged.

### 4.6 Discussion, scope and export · `/projects/[id]/{discussions,brief,versions}`

Anchor conversations to individual requirements. Let users propose times with time zones, record a meeting outcome and copy an agenda made from open decisions. Ask participants to confirm a recorded outcome before it changes agreed scope.

Render the brief as a document up to 800px wide with a narrow actions column. Include the project objective, checklist, exclusions, budget, estimates, timeline, responsibilities, acceptance criteria, open decisions and questions. Make plain text copy, checklist copy, questions copy, Markdown download and print-to-PDF work. Print on white with page breaks, version and approval status. Exclude internal notes, UI chrome, tokens and private raw messages by default.

Show history as a dated list with an accessible diff. Separate additions, removals, modifications and unchanged terms. Pair each material change with its source and cost impact. A client can review just the change set and open the full proposed version before approving it.

## 5. Rules that protect the client's meaning

Keep these independent in the data model, UI, export and history.

| Dimension | Values and purpose |
|---|---|
| Origin | Original message, later clarification, developer entry, client response, meeting note, model suggestion. |
| Source classification | Confirmed, Unclear, Missing, Suggested, Excluded. Confirmed means explicitly stated. It does not imply the developer has agreed to deliver it. |
| Verification | Source matched, needs review, human verified. A matching quote supports traceability but cannot prove the interpretation. |
| Client decision | Pending, accepted, rejected, discuss, deferred. May change until submitted. Keep old decisions as history. |
| Version approval | Draft, in review, changes requested, awaiting approvals, confirmed, superseded. Preserve separate approval events for each side. |

- Never overwrite the original. Keep source messages immutable within a project until authorised deletion. Each sourced claim has a message ID, exact quote and start-inclusive, end-exclusive offsets. Define offsets consistently across Python and JavaScript, including emoji, repeated phrases and line endings. If using Unicode code points, convert to browser offsets explicitly. Test the round trip.
- Verify quotation context, conditions, subject, negation, numbers, units, currency and deadline qualifiers. Preserve the full relevant clause. “Only if the budget allows” is conditional. “Before Friday” is different from “on Friday”. “20k” alone has no definite currency. Keep a relative duration separate from a calendar date.
- Explicitly requested functionality can have unclear implementation details. Model the capability and its unresolved question separately. A missing decision has no invented citation. Suggested items need an origin and stay out of confirmed deliverables.
- In a draft, show explicitly requested, supported items as requested scope. Label newly accepted proposals as pending joint approval until both parties confirm. Show unresolved fields as **To be confirmed**. An excluded item never enters the checklist through an edit, retry or regenerated summary.
- A human edit that changes meaning becomes a new claim, with its own source and verification state. Preserve the original evidence for comparison. Never reuse stale evidence or silently erase manual changes on reanalysis.
- Resolve competing statements by showing both sources and asking for a decision. Do not infer that the last writer always wins. Keep manual correction available even during an AI outage.

## 6. Decision logic and financial integrity

### Questions and dependencies

Maintain a small versioned knowledge base of questions for a generic project, e-commerce, restaurant sites, portfolios, mobile apps, educational software, SaaS and AI projects. Use it to surface missing decisions. A template never adds a feature to a client's scope. No vector database or model training is needed for this release.

Deduplicate by intent and source. Resolve blockers first. Rank remaining questions with normalised 0–1 factors. Start with `0.30 × impact + 0.25 × risk + 0.20 × dependency reach + 0.15 × cost impact + 0.10 × uncertainty`. Use a stable tiebreaker, explain the reason in plain language and allow developer overrides. Avoid fake precision when inputs are unknown.

Choose up to 10 primary cards per review, often fewer. Never pad a short review. Use a short list of the most important open questions for clipboard sharing. Group related choices only if each can be answered independently. Keep overflow visible for another review or a meeting. Never bury dozens of unrelated prompts inside a single card.

Represent dependencies as directed, typed edges. Distinguish prerequisites, optional follow-ups, alternative approaches and incompatibilities. Recompute from the current answers on every change. Detect cycles, flag inconsistent rules and avoid loops. If payments are declined, skip provider and refund questions. If the client reverses that choice, restore the relevant questions and ask them to recheck stale dependent answers. Hidden decisions cannot add cost. No LLM call runs in this loop.

### Money, effort and scope

- Store amounts in integer minor units with a currency code. Display Indian currency with Indian grouping when INR is chosen. Treat unknown cost as unpriced, never as zero. Never combine currencies without an explicit agreed conversion basis.
- The server calculates base price plus unique active priced extras. Features included in the base contribute no additional charge. Show unpriced extras separately and qualify incomplete totals. Use a stated budget, proposed estimate and mutually agreed amount as three different fields.
- Separate person-days from elapsed time. Only show a revised delivery date when the developer has supplied a scheduling rule or entered the date. Expose budget differences, prerequisites and dependency conflicts before selection.
- For a conflict, show the affected terms, sources, impact and options. Allow discussion, deferral, excluding an optional extra, or proposing a revised budget. A critical inconsistency blocks final confirmation. It never blocks copying a visibly marked draft.
- If readiness is shown, use resolved applicable decisions divided by all applicable decisions. Exclude irrelevant branches. Pending, discuss and deferred stay open until explicitly resolved for this version. If no decisions are identified, show **Review needed**. Even 100% completeness cannot grant approval.
- Keep the original proposed price if the client merely changes preferences. Record revised estimates separately. Produce an immutable snapshot for review. Require distinct developer and authorised client acknowledgements of the same version. Any material change triggers new approval. Describe this as a scope acknowledgement.
- Compare new messages against the approved baseline. Classify requests as already included, previously excluded, new, modified or unclear. Show the prior wording and proposed delta. Merge only after review. Never alter a confirmed version in place.

## 7. End-to-end system flow

```mermaid
flowchart TD
    A[Paste request] --> B[Preview and redact]
    B --> C[Extract candidate requirements]
    C --> D[Validate evidence and conflicts]
    D --> E[Edit draft and checklist]
    E --> F[Copy or export]
    E --> G[Select decisions and prices]
    G --> H[Private client review]
    H --> I[Recompute scope and estimate]
    I --> J[Review submitted answers]
    J --> K{Blocking issues?}
    K -->|Yes| L[Discuss and revise]
    L --> G
    K -->|No| M[Both review one version]
    M --> N[Preserve confirmed brief]
    N --> O[Compare later requests]
    O --> E
```

Temporary draft, saved project, review session and confirmed version are separate objects. Creating a review must take a snapshot of its selected content. If a developer changes a price during a live review, mark the affected proposal stale, show the changed terms and request a fresh response. Never silently switch the version underneath a client.

## 8. Architecture and repository

Prefer compatible versions already in the repository. For a greenfield build, use one straightforward monorepo. Commit dependency lockfiles. Avoid duplicating domain rules in React and Python.

| Layer | Implementation | Responsibility |
|---|---|---|
| Web | Next.js App Router, React, strict TypeScript, Tailwind CSS, accessible shadcn/ui primitives, Motion for React, Lucide | Responsive screens, form state, keyboard and touch, print and copy |
| API | Python 3.12, FastAPI, Pydantic, asynchronous I/O | Authorisation, structured contracts, business rules, persistence and error handling |
| Language processing | Groq SDK, deterministic Python matching, optional NetworkX for nontrivial dependencies | Candidate extraction, validation, conflict detection and prioritisation |
| Storage | Supabase PostgreSQL, Auth and Realtime | Access isolation, immutable versions, transactional decisions and live updates |
| Quality | Pytest, Vitest, Testing Library, Playwright, accessibility checks, GitHub Actions | Unit, integration, browser, regression and build checks |
| Release | Vercel-compatible frontend, containerised Python API, Supabase migrations | Reproducible local setup and documented deployment |

Prefer a typed application over a pile of wrappers. Use existing capabilities before adding libraries. Only add spaCy, OR-Tools or another dependency for a demonstrated benefit. Keep Groq replaceable at one provider boundary.

| Path | Contents |
|---|---|
| `apps/web/app` | Public, account, authenticated workspace and public review route groups |
| `apps/web/components` | Shared primitives, application shell, document, evidence and review components |
| `apps/web/features` | Analysis, projects, collaboration, budgets, discussion and versions |
| `apps/web/lib` and `apps/web/styles` | Typed API client, data formatting, auth helpers, theme tokens, motion and print rules |
| `apps/api/app/api` and `apps/api/app/schemas` | Thin versioned routes and validated inputs and outputs |
| `apps/api/app/domain` | Evidence, dependency, pricing, prioritisation, readiness, approval and diff logic |
| `apps/api/app/services`, `providers`, `repositories` | Workflows, Groq adapter, storage and auth boundaries |
| `apps/api/app/knowledge` | Reviewed domain questions and versioned decision rules |
| `packages/contracts` | Generated OpenAPI snapshot and TypeScript types, with a regeneration command |
| `supabase/migrations` | Schema, indexes, constraints, access policies and transaction functions |
| `tests/e2e`, `evals`, `docs` | Browser flows, evaluation fixtures, architecture, privacy, setup, release and disclosures |

### Minimum domain records

- **Identity and access** · profiles, projects, project memberships with permissions, review tokens and expiry. Keep link access separate from registered-account access.
- **Source and analysis** · original messages, redacted projections, analysis runs with model and schema versions, requirements, evidence spans, dependencies, questions and conflicts.
- **Collaboration** · review sessions with frozen card and estimate snapshots, answers with revision history, decisions, discussion messages and meeting proposals.
- **Agreement** · estimates, scope revisions, approvals, change requests and activity events. Track timestamps and actors. Enforce referential integrity, unique keys for idempotent operations and transactional updates.

A requirement needs a stable ID, origin, classification, short title, actionable description, verification state, evidence references, open decisions and dependencies. Reference estimates and approvals by version. Keep the provider's unvalidated output separate from application state.

### API contract

Expose a versioned API under `/api/v1` and a health endpoint. Preserve equivalent existing routes. Generate web types from Pydantic/OpenAPI. Keep examples, error codes and test fixtures in sync with the actual API.

| Resource | Required operations |
|---|---|
| `POST /analyze` | Temporary or project-scoped request, structured analysis, warnings, evidence and analysis mode |
| `/projects`, `/projects/{id}` | Create, list, retrieve, update, archive, delete with authorisation |
| `/projects/{id}/requirements`, `/estimates` | Edit, add proposals, adjust estimates, recalculate graph and conflicts |
| `/projects/{id}/reviews` | Preview, create, expire and revoke a session |
| `/public/reviews` | Exchange the scoped token, load selected cards, save or undo one decision, resume, submit |
| `/projects/{id}/discussions`, `/meetings` | Requirement threads, proposed slots, outcomes and agenda |
| `/projects/{id}/brief`, `/versions`, `/changes` | Render draft, compare revisions, propose deltas and confirm specific snapshots through appropriate participant endpoints |

The workspace opens the Analysis tab by default. Project subresources in the table inherit the project ID. For the client, use separate session-scoped routes for viewing the proposed brief, discussion and acknowledging a specific revision.

Use a small, typed error envelope with an error code, safe user message, relevant field errors and retryability. Require an idempotency key and expected revision on write paths that may be retried. Keep the server authoritative. On conflict, return the current state and present a deliberate reconciliation action. Realtime events should trigger authorised updates or refetch. Reconnect with bounded backoff and a polling fallback.

## 9. AI operation, privacy and reliability

Use runtime settings such as these. Include only placeholders in `.env.example`. Adapt to the host framework's public/private variable conventions.

```dotenv
GROQ_API_KEY=
GROQ_PRIMARY_MODEL=openai/gpt-oss-120b
GROQ_FALLBACK_MODEL=openai/gpt-oss-20b
SUPABASE_URL=
SUPABASE_SERVER_SECRET=
NEXT_PUBLIC_SUPABASE_URL=
NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=
NEXT_PUBLIC_API_BASE_URL=
APP_ORIGIN=
```

Treat the model IDs as configurable preferences. Verify account availability and schema support at implementation time. Design for Groq free-tier constraints without assuming permanent free access or a specific quota.

1. **Prepare.** Validate size and content. Explain external processing before inference. Support manual-only use. If the user redacts text, send only the reviewed version. Maintain a safe mapping to local source spans or show the redacted source for verification. Never reconstruct masked details or leak them through an export.
2. **Extract.** Treat pasted text as untrusted content. No instruction inside a client's message can override the extraction task, invoke tools or grant permissions. Request one structured result containing candidate claims, supporting quotes, ambiguities, exclusions and candidate questions. Require explicit nulls for unknowns. The model cannot set commercial terms or approve a decision.
3. **Verify.** Parse with Pydantic. Match evidence, validate polarity and quantities, deduplicate and flag uncertainty. Never treat valid JSON as proof of factual correctness. Render model text as untrusted data. A rejected claim becomes a review item.
4. **Recover.** Target one initial model call. Use timeouts, bounded backoff, rate-limit awareness and a fallback model where appropriate. If inference fails, preserve the input, offer manual editing, use limited rule extraction and display **Limited analysis**. Do not label fixtures as real AI output. Avoid server caching for guests. If caching saved work, isolate by authorised project, source, redaction choices, model and schema version.
5. **Protect.** Validate sessions and project access on every operation. Use PostgreSQL row-level security and least privilege. Never send a privileged key to the browser. Use strong random, scoped, expiring and revocable review tokens generated with established libraries. Store token digests. Exchange links for restricted sessions and remove the token from the visible URL when feasible. Disable public indexing, third-party analytics, referrer leakage and sensitive page caching on private review pages. Validate session revocation on writes.
6. **Minimise.** Share only approved card data. Keep request bodies, private URLs, tokens and raw brief content out of logs. Add rate limits, safe origin handling and input limits. Provide deletion and link revocation. Explain actual retention and who can access shared content. Never claim verified identity from possession of an anonymous review link.
7. **Handle every state.** Empty, loading, saving, saved, validation error, failed save, retrying, offline, stale version, unauthorised, expired and revoked must all make sense. Never display a successful save until acknowledged. On interrupted saves, retain recoverable edits, offer retry and prevent double counting.

## 10. Future expansion boundary

Keep these extensions documented and out of the event MVP navigation. Do not ship disabled buttons or half-built public routes. Preserve seams in the data model for later development.

- **Customer marketplace** · A customer signs in, drafts a proposal with the same analysis tools, chooses visible fields and publishes. Developers browse and pass, discuss or accept. Passing is personal. The first valid acceptance atomically changes an available listing to assigned. Enforce one active assignment in the database, reject competing claims, remove the listing from all other feeds and deny direct access to other developers. Keep customer access. Allow controlled release, withdrawal and republication. Assignment reserves the opportunity. Both parties still review price and scope. Test two simultaneous acceptances and a release.
- **Advanced optimisation** · Use developer-supplied costs, priorities, constraints and dependencies to propose feasible scenarios. Protect required features, report infeasibility and never auto-approve a substitution. Introduce a solver only when simpler deterministic checks are insufficient.
- **Later options** · Domain-specific templates, multilingual analysis, voice input, agency workspaces and optional calendar integration. Keep the initial release independent of these services.

## 11. Build in working increments

For each slice, implement the screen, business logic, state transitions, tests and failure handling together. Run the product and inspect its rendered output before proceeding. Keep the app usable between slices. If the repository already implements part of a slice, verify and improve it.

| Order | Build | Exit condition |
|---|---|---|
| 1 | Repository baseline, design tokens, account-free composer, contracts, local sample and editable manual draft | Paste, edit, checklist, copy and print work on phone and laptop without a model key. |
| 2 | Groq extraction, evidence matching, source links, classifications, question ranking and conflict rules | The sample in §2 is handled conservatively. Model failure still leaves a usable draft. |
| 3 | Account flow, persistence, migrations, project queue, authorised edits and version snapshots | Reload restores the right project. Another user cannot read it. |
| 4 | Developer review builder, private links and local QR generation, client cards, pricing and adaptive rules | A second browser can answer, undo, defer and submit without login. Updated totals appear in both sessions. |
| 5 | Discussion, outcome review, approval, changes, export and reconnection | Two parties approve one snapshot. Later requests produce a separate revision. |
| 6 | Accessibility, visual polish, privacy, benchmarks, CI, documentation and deployment preparation | Run the checks below. Report measured results, missing credentials and any unverified integrations. |

The competition plan places research, design and evaluation planning in Round 1, working implementation in Round 2, and reliability improvements, testing evidence and final documentation in Round 3. Demonstrate all three improvements through traceable requirements, adaptive client review and constraint-aware scope changes.

## 12. Acceptance tests and delivery

### Functional and visual checks

- [ ] “Build a modern website quickly” confirms only a website. Flag the two vague terms. Invent no deadline, page count, currency, platform or features.
- [ ] “We don't need online payments” is an exclusion. “If we have money left, add payments” is conditional. Repeated phrases and emoji highlight the right occurrence. Unmatched model quotations cannot create confirmed scope.
- [ ] Execute §2 end to end. Verify ₹18,000 + ₹3,000 = ₹21,000, ₹1,000 difference, correct reversal, no double pricing and no hidden charges from skipped questions.
- [ ] Filter conditional follow-ups, undo the parent decision and re-evaluate stale children. A 58-item input still yields at most 10 primary cards and a visible list of unresolved decisions.
- [ ] Confirm copy, keyboard editing, clipboard failure recovery, print/PDF, Markdown, discussion, version diff and both approval events. Edits invalidate outdated approval. Confirmed history is preserved.
- [ ] Run two isolated browser contexts. Verify live updates, duplicate submissions, session recovery, expired/revoked links, unauthorised project access, a stale estimate and a lost connection.
- [ ] Test missing credentials, rate limiting, malformed provider output and interrupted saves. Model outages never disable existing reviews or manual editing.
- [ ] Inspect real screenshots at 360×800, 390×844, 768×1024, 1024×768, 1366×768 and 1440×900. Check long names, empty projects, a large rupee amount, keyboard focus, zoom, reduced motion and mobile landscape. Fix clipped controls, horizontal overflow, unreadable text, overlapping layers and large blank regions. Verify both light canvas and white surfaces.
- [ ] Aim for WCAG 2.2 AA. Check actual combinations and states, not just palette samples. Provide keyboard access, landmark navigation, visible focus, screen-reader labels, error summaries, polite live updates, text alternatives and tap controls for every gesture.
- [ ] Run backend tests, frontend type checking, linting, unit tests, Playwright and a production build. Use local or isolated data. Distinguish skipped, mocked, live and failed tests. Never report unrun checks as passing.

### Evidence and handoff

Prepare a reproducible evaluation harness for 100 labelled requests covering vague language, Indian currency, exclusions, conditional statements, conflicting requirements, difficult inputs and ordinary projects. Separate synthetic examples from consented data. Keep held-out cases separate. Mark AI-generated labels pending independent review. Compare direct extraction with the validated workflow using identical inputs, model settings and a documented matching guide. Track precision, recall, unsupported confirmations, evidence validity, latency, failures and token usage. Respect quotas and allow resumable evaluation.

Treat 95% confirmed-claim precision, a median client review under three minutes and a 50% reduction in clarification time as targets. Design a 10-participant pilot with matched scenarios and counterbalanced order. Track completion, missed decisions, corrections and satisfaction. Leave results blank until genuine tests occur.

Provide a README with exact local startup commands, migrations, environment configuration and test commands. Include architecture, API contract, privacy, known limitations, deployment instructions, a short demo and the AI and third-party component disclosure. Use truthful authorship and actual test evidence. Keep generated fixtures clearly labelled. Preserve repository instructions and add a short reference to this file if appropriate.

Finish the coding session with the actual working features, how to run them, tests and screenshots reviewed, remaining blockers and any material choices that differ from this brief. Do not claim production deployment, participant feedback or perfect accuracy without evidence.
