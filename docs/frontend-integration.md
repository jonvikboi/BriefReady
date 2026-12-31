# Frontend Integration Guide (Handoff for Ankit Pai N)

**Prepared by:** Joshua Jose (Backend & Database Architecture, Team 141 coders)  
**Target Consumer:** Ankit Pai N & Next.js Frontend (`apps/web/`)

All existing routes and generated types in `packages/contracts/api.ts` remain **100% backward-compatible**. The new backend endpoints extend `/api/v1` so the frontend never needs to reverse-engineer database schemas or duplicate pricing/conflict/readiness calculations.

---

## 1. Quick Rules for Frontend Calls

1. **Same-Origin Proxy:** Keep `NEXT_PUBLIC_API_BASE_URL=/api/v1` and call all endpoints through the existing `api()` helper in `apps/web/lib/api.ts` (`credentials: "include"` sends the `HttpOnly` `br` cookie automatically).
2. **Bearer Auth Option:** Login/register responses also include `access_token` for non-cookie API consumers, and backend dependencies validate both the `br` cookie and `Authorization: Bearer <token>` (including Supabase JWTs).
3. **Never Convert Money to Floats in Requests:** Send integer minor currency units (`INR 20,000` -> `2000000`, `INR 18,000` -> `1800000`, `INR 3,000` -> `300000`). Use `money(draft, minorUnits)` from `apps/web/lib/api.ts` for Indian Rupee formatting (`₹21,000`).
4. **Always Send `rev` and `key` on Mutations:** Pass the latest `project.rev` and a fresh UUID `key` per logical user click. On network failure, retry with the **exact same `key`** to guarantee idempotency. On `409 Conflict`, display `error.current` so the user can review and reconcile changes safely.

---

## 2. Authentication & Profile Flows

```ts
// Restore authenticated session + developer profile on app boot
const session = await api<{
  authenticated: boolean;
  remote_auth: boolean;
  profile: {
    id: string;
    email: string;
    full_name: string;
    organization: string;
    timezone: string;
    default_currency: "INR" | "USD" | "EUR" | "GBP";
    bio: string;
  } | null;
}>("/auth/session");

// Update developer profile
await api("/profile", {
  full_name: "Ankit Pai N",
  organization: "141 coders",
  timezone: "Asia/Kolkata",
  default_currency: "INR",
}, "PATCH");
```

---

## 3. One-Step Project Creation From Client Message

Use `POST /api/v1/projects/from-message` when a signed-in developer submits a client message directly from `/projects/new`:

```ts
const res = await api("/projects/from-message", {
  text: clientMessage,
  title: "Clothing Store",
  client: "Priya Boutique",
  base_estimate_minor: 1800000, // Optional INR 18,000
  key: crypto.randomUUID(),
});
// Returns { project, dashboard, replayed }
```

To copy/export a brief **without** creating a client review link:

```ts
const brief = await api(`/projects/${projectId}/brief/export`);
// brief.markdown, brief.checklist_text, brief.open_questions_text, brief.budget, brief.timeline
```

---

## 4. Private Client Review Flow (`/review/{token}`)

Both `/review#<token>` and `/review/<token>` are supported:

1. **Exchange token for scoped guest session** (immediately remove raw token from visible URL with `history.replaceState`):
   ```ts
   const res = await api("/public/reviews/exchange", { token });
   sessionStorage.review = res.session;
   ```
2. **Resume on page reload:** Call `GET /api/v1/public/reviews` with `Authorization: Bearer ${sessionStorage.review}`.
3. **Save / modify / undo / submit decisions:**
   - `POST /api/v1/public/reviews/answer` (`{ rev, key, id: cardId, value: "Include" | "Exclude" | "Discuss" | "Deferred" | ... }`)
   - `POST /api/v1/public/reviews/undo` (`{ rev, key }`)
   - `POST /api/v1/public/reviews/submit` (`{ rev, key }`)
4. **Handle `410 Gone` cleanly:** Expired or revoked links return `410` with a safe user-facing message (`"This link has expired or was revoked. Request a fresh link."`). Clear `sessionStorage.review` and prompt the client to request a fresh link.

---

## 5. Real-Time Developer Dashboard (SSE + Polling Fallback)

### Primary: Authenticated Server-Sent Events (Works Locally & Hosted)

```ts
function subscribeDashboard(
  projectId: string,
  initialRev: number,
  onSummary: (summary: DashboardSummary) => void,
) {
  let lastRev = initialRev;
  let es: EventSource | null = new EventSource(
    `/api/v1/projects/${projectId}/events?since_rev=${lastRev}`,
    { withCredentials: true },
  );

  const handle = (evt: MessageEvent) => {
    const summary = JSON.parse(evt.data);
    lastRev = summary.rev;
    onSummary(summary);
  };

  for (const name of [
    "dashboard_snapshot",
    "client_answer",
    "client_undo",
    "client_submit",
    "client_discussion_message",
    "meeting_outcome_confirmed",
    "client_version_confirmed",
  ]) {
    es.addEventListener(name, handle);
  }

  return () => es?.close();
}
```

### Fallback: Lightweight Revision-Aware Polling

When SSE or Supabase Realtime is unavailable, poll:

```ts
const { changed, summary } = await api(
  `/projects/${projectId}/dashboard?since_rev=${currentRev}`,
);
if (changed) {
  // summary includes:
  // - review_completion_percentage
  // - accepted_features, rejected_features
  // - pending_discussions, open_discussion_threads
  // - budget (stated_budget_minor, base_cost_minor, revised_estimate_minor, budget_overrun_minor, within_budget)
  // - timeline (total_person_days, estimated_elapsed_days, parallel_tracks)
  // - outstanding_conflicts
  // - readiness (resolved_applicable, total_applicable, percentage, label, ready_for_approval)
  // - recent_activity
}
```

---

## 6. Budget Optimization, Discussions, Meetings & Delta Scope Reviews

- **Feature parallel tracks & priority:** `PATCH /api/v1/projects/{pid}/estimates/{card_id}` with `{ rev, key, additional_cost_minor, effort_person_days, parallel_track, included_in_base, priority, mandatory }`.
- **Advisory OR-Tools CP-SAT recommendation:** `POST /api/v1/projects/{pid}/optimize` with `{ max_budget_minor, mandatory_card_ids, priorities }`. Display `conflicts[]` whenever `feasible === false`; never auto-apply.
- **Requirement-anchored discussions:**
  - Create: `POST /api/v1/projects/{pid}/discussions/threads` (pass `internal_only: true` for developer-private notes).
  - Reply: `POST /api/v1/projects/{pid}/discussions/threads/{discussion_id}/messages` (or `/public/reviews/discussions/{discussion_id}/messages` for clients).
  - Resolve: `POST /api/v1/projects/{pid}/discussions/threads/{discussion_id}/resolve`.
- **Meeting proposals & provisional outcomes:**
  - Auto-agenda preview: `GET /api/v1/projects/{pid}/meetings/agenda`.
  - Propose slots: `POST /api/v1/projects/{pid}/meetings/proposals`.
  - Record provisional outcome: `POST /api/v1/projects/{pid}/meetings/proposals/{meeting_id}/outcome`.
  - Confirm outcome: developer hits `/projects/{pid}/meetings/proposals/{meeting_id}/outcome/confirm`; client hits `/public/reviews/meetings/{meeting_id}/outcome/confirm`. Only once both confirm does `applied_to_draft` become `true`.
- **Scope change analysis & delta review links:**
  - Classify later request: `POST /api/v1/projects/{pid}/scope-changes/analyze` -> returns one of `Already included`, `Previously excluded`, `New requirement`, `Modified requirement`, `Clarification required`.
  - Create changed-decisions-only review link: `POST /api/v1/projects/{pid}/reviews/delta` -> returns `{ token, review_url_path, card_ids, is_delta_review: true }`.
