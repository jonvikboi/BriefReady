import type { DashboardSummary } from "./api";

/** Realtime only invalidates the local view. Every read is authorised by FastAPI. */
export function watch(id: string, refresh: () => void) {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL,
    key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
  if (!url || !key) return;
  let closed = false,
    dispose: undefined | (() => void);
  void import("@supabase/supabase-js")
    .then(({ createClient }) => {
      if (closed) return;
      const supabase = createClient(url, key, {
        auth: {
          persistSession: false,
          autoRefreshToken: false,
          detectSessionInUrl: false,
        },
      });
      let last = 0;
      const channel = supabase
        .channel("brief-" + id)
        .on("broadcast", { event: "refresh" }, () => {
          if (Date.now() - last > 1000) {
            last = Date.now();
            refresh();
          }
        })
        .subscribe();
      dispose = () => {
        void supabase.removeChannel(channel);
      };
    })
    .catch(() => {
      /* Polling remains active. */
    });
  return () => {
    closed = true;
    dispose?.();
  };
}

const PROJECT_SSE_EVENTS = [
  "dashboard_snapshot",
  "client_answer",
  "client_undo",
  "client_submit",
  "client_discussion_message",
  "meeting_outcome_confirmed",
  "client_version_confirmed",
  "developer_requirements",
  "developer_estimates",
  "developer_reviews",
  "developer_revoke",
  "developer_edit",
  "developer_message",
  "developer_versions",
  "developer_confirm",
  "project_updated",
  "requirement_added",
  "requirement_updated",
  "requirement_removed",
  "estimate_updated",
  "review_created",
  "delta_review_created",
  "features_regenerated",
  "discussion_created",
  "discussion_message",
  "discussion_updated",
  "meeting_proposed",
  "meeting_outcome_recorded",
  "version_confirmed",
  "scope_change_detected",
];

/** Authenticated Server-Sent Events subscription with revision deduplication. */
export function subscribeProjectEvents(
  id: string,
  sinceRev: number,
  onSummary: (summary: DashboardSummary) => void,
  onStatus?: (live: boolean) => void,
) {
  if (typeof window === "undefined" || typeof EventSource === "undefined") {
    return;
  }
  const base = process.env.NEXT_PUBLIC_API_BASE_URL || "/api/v1";
  let lastRev = sinceRev;
  const es = new EventSource(
    `${base}/projects/${encodeURIComponent(id)}/events?since_rev=${sinceRev}`,
    { withCredentials: true },
  );
  const handle = (evt: MessageEvent) => {
    try {
      const summary = JSON.parse(evt.data) as DashboardSummary;
      onStatus?.(true);
      if (typeof summary?.rev === "number" && summary.rev > lastRev) {
        lastRev = summary.rev;
        onSummary(summary);
      }
    } catch {
      /* Ignore malformed event frame; polling fallback remains active. */
    }
  };
  es.onopen = () => onStatus?.(true);
  es.onerror = () => onStatus?.(false);
  for (const name of PROJECT_SSE_EVENTS) {
    es.addEventListener(name, handle);
  }
  return () => {
    es.close();
  };
}
