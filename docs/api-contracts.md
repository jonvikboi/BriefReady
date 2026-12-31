# BriefReady API Contracts (`/api/v1`)

Machine-readable OpenAPI 3.1 schema: [openapi.json](../packages/contracts/openapi.json)  
Generated TypeScript definitions: [api.ts](../packages/contracts/api.ts)  
Regenerate contracts after any API schema change: `npm run contracts`

---

## Conventions

- **Base path:** `/api/v1` (plus `GET /health`)
- **Monetary values:** Integer minor currency units (`INR 20,000` = `2000000` paise; `INR 18,000` = `1800000`; `INR 3,000` = `300000`). Never floating-point.
- **Authentication:**
  - Developer routes accept either the `HttpOnly` cookie `br` set on login/register **or** `Authorization: Bearer <token>` (local session token or Supabase JWT).
  - Public client review routes accept `Authorization: Bearer <guest_session>` obtained from `POST /api/v1/public/reviews/exchange`.
- **Concurrency & Idempotency:** All versioned mutations require `rev` (current project revision) and `key` (unique client-generated idempotency string, 8–100 chars). Retry network errors with the **same** `key`.
- **Standard Error Envelope:**

```json
{
  "code": "409",
  "message": "New activity. Review current terms before retrying.",
  "fields": {},
  "retryable": true,
  "current": { "...authoritative current project/review view..." }
}
```

- **Rate Limits (per IP, 60-second window):**
  - `/api/v1/analyze`: 20 req/min
  - `/api/v1/auth/*`: 20 req/min
  - `/api/v1/public/reviews/exchange`: 20 req/min
  - `/api/v1/public/reviews/*`: 120 req/min
  - Authenticated write routes: 200 req/min
  - Throttled responses return HTTP `429` with `Retry-After: 60`.

---

## 1. Health & AI Analysis

### `GET /health`
Returns service readiness and active storage/auth/AI modes.

```json
{
  "ok": true,
  "analysis": "limited",
  "storage": "sqlite",
  "auth": "local"
}
```

### `POST /api/v1/analyze`
Runs the existing conservative rule + optional Groq extraction engine without persisting a project.

```json
{
  "text": "I need a modern clothing e-commerce website like Myntra with online payments. My budget is ₹20,000. I need it quickly. I will provide the product photos. Don't include a mobile application.",
  "manual": false,
  "title": "Clothing Store",
  "client": "Priya Boutique"
}
```

### `POST /api/v1/calculate`
Stateless deterministic calculation of dependency graph, estimate totals, budget overrun, and normalized brief rows for a `Draft`.

---

## 2. Authentication & Developer Profiles

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/v1/auth/register` (alias `/signup`) | Create account; sets `br` cookie and returns `{ email, recovery, access_token }` |
| `POST` | `/api/v1/auth/login` (alias `/signin`) | Sign in; sets `br` cookie and returns `{ email, recovery, access_token }` |
| `POST` | `/api/v1/auth/logout` (alias `/signout`) | Revoke active session and clear `br` cookie |
| `POST` | `/api/v1/auth/recover` (alias `/password-reset-request`) | Trigger Supabase recovery email (when remote Auth enabled) |
| `POST` | `/api/v1/auth/reset` (alias `/password-reset`) | Reset password using recovery code/token and revoke all old sessions |
| `GET` | `/api/v1/me` | Legacy lightweight session probe `{ email, remote }` |
| `GET` | `/api/v1/auth/session` | Full session restoration `{ authenticated, profile, remote_auth }` |
| `GET` | `/api/v1/profile` | Get authenticated developer profile |
| `PATCH` / `PUT` | `/api/v1/profile` | Update developer profile (`full_name`, `organization`, `timezone`, `default_currency`, `bio`) |

**Example `PATCH /api/v1/profile` request:**

```json
{
  "full_name": "Joshua Jose",
  "organization": "141 coders - CHRIST University",
  "timezone": "Asia/Kolkata",
  "default_currency": "INR",
  "bio": "Full-stack & backend engineer"
}
```

---

## 3. Projects & Role-Based Access (`project_members`)

| Method | Endpoint | Role | Description |
|---|---|---|---|
| `GET` | `/api/v1/projects` | Auth | List all owned and shared projects |
| `POST` | `/api/v1/projects` | Auth | Create project from an existing `Draft` (`Action` payload) |
| `POST` | `/api/v1/projects/from-message` | Auth | Save immutable original client message, run AI analysis, persist validated results |
| `GET` | `/api/v1/projects/{pid}` | Viewer+ | Retrieve full project workspace view |
| `PATCH` | `/api/v1/projects/{pid}` | Editor+ | Update metadata, timeline, acceptance criteria, currency, budget/base/agreed estimates |
| `POST` | `/api/v1/projects/{pid}/archive` | Owner | Toggle archive state |
| `DELETE` | `/api/v1/projects/{pid}` | Owner | Permanently delete project and cascade all child records (`{ rev, key }`) |
| `GET` | `/api/v1/projects/{pid}/members` | Viewer+ | List project collaborators and roles |
| `POST` | `/api/v1/projects/{pid}/members` | Owner | Invite/add collaborator `{ email, role: "editor" | "viewer" }` |
| `PATCH` | `/api/v1/projects/{pid}/members/{email}` | Owner | Change collaborator role |
| `DELETE` | `/api/v1/projects/{pid}/members/{email}` | Owner | Remove collaborator |

**Example `POST /api/v1/projects/from-message` request:**

```json
{
  "text": "I need a modern clothing e-commerce website like Myntra with online payments. My budget is ₹20,000. I need it quickly. I will provide the product photos. Don't include a mobile application.",
  "title": "Clothing Store",
  "client": "Priya Boutique",
  "base_estimate_minor": 1800000,
  "key": "proj-create-0001"
}
```

---

## 4. Requirements Management

| Method | Endpoint | Role | Description |
|---|---|---|---|
| `GET` | `/api/v1/projects/{pid}/requirements` | Viewer+ | List requirements with evidence, history, priority, mandatory flags |
| `POST` | `/api/v1/projects/{pid}/requirements` | Editor+ | Bulk replace/update requirements & cards (existing workspace contract) |
| `POST` | `/api/v1/projects/{pid}/requirements/add` | Editor+ | Add manually proposed feature (`origin: "Developer entry"`) |
| `PATCH` | `/api/v1/projects/{pid}/requirements/{req_id}` | Editor+ | Edit requirement while preserving original quote in `previous` |
| `DELETE` | `/api/v1/projects/{pid}/requirements/{req_id}` | Editor+ | Remove irrelevant suggestion (logged in `activity_logs`) |

**Example `POST /api/v1/projects/{pid}/requirements/add` request:**

```json
{
  "rev": 1,
  "key": "req-add-0002",
  "title": "GST invoice export",
  "detail": "Generate downloadable PDF invoices for each completed order",
  "classification": "Suggested",
  "section": "Deliverables",
  "priority": 4,
  "mandatory": false
}
```

---

## 5. Budget, Parallel Estimates & OR-Tools CP-SAT Recommendations

| Method | Endpoint | Role | Description |
|---|---|---|---|
| `GET` | `/api/v1/projects/{pid}/estimates` | Viewer+ | Deterministic budget breakdown, parallel timeline, conflicts, readiness |
| `POST` | `/api/v1/projects/{pid}/estimates` | Editor+ | Update base/budget/agreed/currency (existing workspace contract) |
| `PATCH` | `/api/v1/projects/{pid}/estimates/{card_id}` | Editor+ | Update feature price (minor units), effort days, `parallel_track`, `included_in_base`, `priority`, `mandatory` |
| `POST` | `/api/v1/projects/{pid}/optimize` | Viewer+ | Advisory Google OR-Tools CP-SAT priority-maximizing scope recommendation within budget |

**Example `GET /api/v1/projects/{pid}/estimates` response (INR 20,000 budget, INR 18,000 base, INR 3,000 tracking selected):**

```json
{
  "project_id": "2bf19748dcb0244a9ec0227893d6fb5a",
  "rev": 4,
  "budget": {
    "currency": "INR",
    "stated_budget_minor": 2000000,
    "base_cost_minor": 1800000,
    "extras_cost_minor": 300000,
    "revised_estimate_minor": 2100000,
    "agreed_amount_minor": null,
    "budget_difference_minor": 100000,
    "budget_overrun_minor": 100000,
    "within_budget": false,
    "estimate_complete": true,
    "price_agreement_required": true
  },
  "timeline": {
    "total_person_days": 9.0,
    "estimated_elapsed_days": 5.0,
    "parallel_tracks": { "backend": 5.0, "design": 4.0 },
    "target_timeline": "3 weeks",
    "schedule_note": "Parallel execution across 2 tracks reduces elapsed work from 9 person-days to 5 elapsed days."
  }
}
```

**Example `POST /api/v1/projects/{pid}/optimize` request & response:**

```json
// Request
{
  "max_budget_minor": 2200000,
  "mandatory_card_ids": ["card-tracking"],
  "priorities": { "card-auth": 4, "card-tracking": 5, "card-analytics": 4 }
}

// Feasible Response
{
  "feasible": true,
  "solver": "ortools_cp_sat",
  "message": "Optimal priority-maximizing scope found within budget. Recommendations are advisory until confirmed by developer and client.",
  "conflicts": [],
  "estimated_cost_minor": 2150000,
  "budget_limit_minor": 2200000,
  "remaining_budget_minor": 50000,
  "total_priority_score": 13,
  "advisory_only": true
}
```

---

## 6. Private Review Sessions & Public Client Endpoints

### Developer Review Controls
| Method | Endpoint | Role | Description |
|---|---|---|---|
| `GET` | `/api/v1/projects/{pid}/review-sessions` | Viewer+ | List review session audit records (never exposes raw token or hash) |
| `POST` | `/api/v1/projects/{pid}/review-sessions` | Editor+ | Create private review link with `card_ids`, `expires_in_days` (1–90) or `expires_in_hours` (1–2160) |
| `POST` | `/api/v1/projects/{pid}/reviews` | Editor+ | Legacy create review link (`Action`: `ids`, `days`) |
| `POST` | `/api/v1/projects/{pid}/reviews/delta` | Editor+ | Create focused review link containing ONLY changed scope-change decisions |
| `POST` | `/api/v1/projects/{pid}/preview` | Editor+ | Stateless interactive phone preview (never saved) |
| `POST` | `/api/v1/projects/{pid}/revoke` | Editor+ | Immediately revoke active link and terminate all guest sessions |

### Public Anonymous Client Endpoints (`/review/{token}`)
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `POST` | `/api/v1/public/reviews/exchange` | None | Exchange raw invitation `{ token }` for scoped Bearer `session` + restricted review payload (`410` if expired/revoked) |
| `GET` | `/api/v1/public/reviews` | Guest Bearer | Resume / poll current review state |
| `POST` | `/api/v1/public/reviews/answer` | Guest Bearer | Save or modify an individual card decision `{ rev, key, id, value }` |
| `POST` | `/api/v1/public/reviews/undo` | Guest Bearer | Undo the most recent decision `{ rev, key }` |
| `POST` | `/api/v1/public/reviews/submit` | Guest Bearer | Submit final review responses `{ rev, key }` |
| `GET` | `/api/v1/public/reviews/discussions` | Guest Bearer | View non-internal discussions for this review |
| `POST` | `/api/v1/public/reviews/discussions/{discussion_id}/messages` | Guest Bearer | Post a client reply to a shared discussion thread |
| `GET` | `/api/v1/public/reviews/meetings` | Guest Bearer | View meeting proposals and provisional outcomes |
| `POST` | `/api/v1/public/reviews/meetings/{meeting_id}/outcome/confirm` | Guest Bearer | Confirm a provisional meeting outcome |
| `POST` | `/api/v1/public/reviews/versions/{version_number}/confirm` | Guest Bearer | Acknowledge/confirm a proposed brief version |

---

## 7. Discussions & Meeting Management

| Method | Endpoint | Role | Description |
|---|---|---|---|
| `GET` | `/api/v1/projects/{pid}/discussions/threads` | Viewer+ | List discussions (`?status=open\|resolved&requirement_id=...`) |
| `POST` | `/api/v1/projects/{pid}/discussions/threads` | Editor+ | Create requirement-anchored thread (optional `internal_only: true`) |
| `POST` | `/api/v1/projects/{pid}/discussions/threads/{discussion_id}/messages` | Editor+ | Append message to thread |
| `POST` | `/api/v1/projects/{pid}/discussions/threads/{discussion_id}/resolve` | Editor+ | Mark thread resolved or reopened (`{ rev, key, resolved }`) |
| `GET` | `/api/v1/projects/{pid}/meetings/agenda` | Viewer+ | Auto-generate structured agenda from conflicts, unresolved requirements, open decisions, and open discussions |
| `GET` | `/api/v1/projects/{pid}/meetings/proposals` | Viewer+ | List meeting proposals |
| `POST` | `/api/v1/projects/{pid}/meetings/proposals` | Editor+ | Propose meeting slots (`start_iso`, `end_iso`, `label`), timezone, and auto-agenda |
| `POST` | `/api/v1/projects/{pid}/meetings/proposals/{meeting_id}/outcome` | Editor+ | Record **provisional** meeting outcome (does not change scope until both parties confirm) |
| `POST` | `/api/v1/projects/{pid}/meetings/proposals/{meeting_id}/outcome/confirm` | Editor+ | Developer confirmation of provisional outcome |

---

## 8. Brief Export, Immutable Versions & Scope Changes

| Method | Endpoint | Role | Description |
|---|---|---|---|
| `GET` | `/api/v1/projects/{pid}/brief/export` | Viewer+ | Export copyable Markdown, checklist, and prioritized questions without sharing a review link |
| `GET` | `/api/v1/projects/{pid}/versions/list` | Viewer+ | List all immutable brief versions |
| `GET` | `/api/v1/projects/{pid}/versions/{version_number}` | Viewer+ | Inspect a specific version snapshot |
| `POST` | `/api/v1/projects/{pid}/versions` | Editor+ | Freeze a new version for two-party approval (blocks with `409` on critical conflicts or pending decisions) |
| `POST` | `/api/v1/projects/{pid}/versions/{version_number}/confirm` | Editor+ | Developer confirms a specific version |
| `GET` | `/api/v1/projects/{pid}/scope-changes` | Viewer+ | List classified scope change requests |
| `POST` | `/api/v1/projects/{pid}/scope-changes/analyze` | Editor+ | Compare a later message against the confirmed baseline into the 5 canonical classifications |
| `POST` | `/api/v1/projects/{pid}/merge` | Editor+ | Add a scope change proposal into the working draft without mutating confirmed versions |

---

## 9. Real-Time Dashboard Summaries, Activity Logs & SSE

| Method | Endpoint | Role | Description |
|---|---|---|---|
| `GET` | `/api/v1/projects/{pid}/dashboard` | Viewer+ | Authoritative dashboard summary + polling fallback (`?since_rev=<int>`) |
| `GET` | `/api/v1/projects/{pid}/events` | Viewer+ | Authenticated SSE stream (`Last-Event-ID` / `?since_rev=` reconnection catch-up; `?once=true` for single snapshot) |
| `GET` | `/api/v1/projects/{pid}/activity` | Viewer+ | Normalized activity audit log (`?limit=50`) |

## Client review and pricing behaviour

The guest calculation response contains `answers`, `state` and `rows`. Replace local answers with the returned active answers when a parent decision changes. A hidden follow-up must be answered again if it becomes relevant.

The project preview validates responses against the server's selected cards and current revision. It never writes a decision. Live swipe and button decisions use the same answer endpoint. A submitted review and a version acknowledgement remain separate actions.

Client versions include only `number`, `title`, `date`, `status`, `approvals`, `rows` and `diff`. Only versions associated with the current link appear. Source records, earlier evidence and internal metadata are private. Review wording and shared document rows may still contain quoted text, so inspect them before sharing.

In the budget breakdown, `within_budget` is null when pricing is incomplete unless the known subtotal already exceeds the budget. Delta review effort accepts 0 to 10,000 person-days per proposed change.
