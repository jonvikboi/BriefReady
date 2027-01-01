import type { components } from "../../../packages/contracts/api";
type S = components["schemas"];
export type Card = Required<S["Card"]>;
export type Item = Required<S["Item"]>;
export type Draft = Omit<Required<S["Draft"]>, "cards" | "items"> & {
  cards: Card[];
  items: Item[];
};
export type State = {
  active: string[];
  pending: string[];
  total: number | null;
  unknown: string[];
  over: number;
  days: number;
  conflicts: string[];
  options: Record<string, string>;
};
type Version = {
  title: string;
  status: string;
  number: number;
  approvals: Record<string, string>;
  date: string;
  rows: Record<string, string>;
  diff: Record<string, string[]>;
};
export type UserState = {
  email: string;
  remote: boolean;
  guest?: boolean;
  guest_expires?: number | null;
  storage?: "sqlite" | "postgresql" | "disabled";
};
export type DashboardSummary = {
  project_id: string;
  title: string;
  rev: number;
  updated: string;
  status: string;
  archived: boolean;
  review_completion_percentage: number;
  review_submitted: boolean;
  review_active: boolean;
  total_features: number;
  accepted_count: number;
  rejected_count: number;
  pending_count: number;
  deferred_count: number;
  discuss_count: number;
  last_activity_at: string;
  last_activity_summary: string;
  review_expires_at: number | null;
  accepted_features: Record<string, unknown>[];
  rejected_features: Record<string, unknown>[];
  pending_discussions: number;
  open_discussion_threads: Record<string, unknown>[];
  budget: Record<string, unknown>;
  timeline: {
    total_person_days: number;
    estimated_elapsed_days: number;
    parallel_tracks: Record<string, number>;
    target_timeline: string;
    schedule_note: string;
  };
  outstanding_conflicts: Record<string, unknown>[];
  readiness: Record<string, unknown>;
  recent_activity: {
    actor: string;
    action: string;
    date: string;
    value?: string;
    rev: number;
    question?: string;
  }[];
};
export type InstantShareResult = {
  project: Project;
  token: string;
  review_url_path: string;
  expires: number;
  dashboard: DashboardSummary;
  replayed: boolean;
};
export type Project = {
  role?: "owner" | "editor" | "viewer";
  guest?: boolean;
  guest_expires?: number | null;
  dashboard?: DashboardSummary;
  id: string;
  draft: Draft;
  state: State;
  rows: Record<string, string>;
  rev: number;
  updated: string;
  archived: boolean;
  status: string;
  review?: {
    submitted: boolean;
    expires: number;
    stale: string;
    ids: string[];
  };
  token?: string;
  session?: string;
  submitted?: boolean;
  stale?: string;
  undo?: boolean;
  versions: Version[];
  threads: {
    id: string;
    anchor: string;
    kind: string;
    text: string;
    actor: string;
    date: string;
    confirmed: string[];
  }[];
  changes: {
    id: string;
    card_id?: string;
    classification?: string;
    text: string;
    kind: string;
    prior: string;
    baseline: number;
    merged: boolean;
  }[];
  history: {
    actor: string;
    action: string;
    date: string;
    value: string;
    rev: number;
    estimate: number | null;
    currency: string;
    version: number;
    question: string;
  }[];
};
export type Write = (
  op: string,
  data?: Partial<S["Action"] & S["DeltaReviewCreateRequest"]>,
) => Promise<Project | undefined>;
export type Props = { p: Project; write: Write; busy: boolean };
export const uid = () => crypto.randomUUID();
export async function api<T>(
  path: string,
  data?: object,
  method = data ? "POST" : "GET",
): Promise<T> {
  const res = await fetch(
    (process.env.NEXT_PUBLIC_API_BASE_URL || "/api/v1") + path,
    {
      method,
      credentials: "include",
      cache: "no-store",
      headers: {
        "Content-Type": "application/json",
        ...(path.startsWith("/public/")
          ? { Authorization: "Bearer " + (sessionStorage.review || "") }
          : {}),
      },
      body: JSON.stringify(data),
      signal: AbortSignal.timeout(35000),
    },
  );
  const json = await res
    .json()
    .catch(() => ({ message: "Service unavailable. Try again." }));
  if (!res.ok)
    throw Object.assign(
      new Error(json?.message || `Request failed (HTTP ${res.status}).`),
      {
        status: res.status,
        current: json?.current,
      },
    );
  return json;
}
export const money = (d: Draft, n: number | null) =>
  n == null
    ? "Unpriced"
    : new Intl.NumberFormat(d.currency === "INR" ? "en-IN" : "en-US", {
        style: "currency",
        currency: d.currency,
        minimumFractionDigits: n % 100 ? 2 : 0,
      }).format(n / 100);
export const date = (v: string) => new Date(v).toLocaleString();
const subject = (value: string) =>
  value
    .toLowerCase()
    .replace(/\bapplication\b/g, "app")
    .replace(/^[ .?]+|[ .?]+$/g, "");
export function checklist(d: Draft, confirmed = false) {
  const excluded = new Set(
    d.items
      .filter((i) => i.classification === "Excluded")
      .map((i) => subject(i.title)),
  );
  return [
    ...d.items
      .filter(
        (i) =>
          i.classification === "Confirmed" &&
          i.section === "Deliverables" &&
          !d.cards.some(
            (c) => c.item === i.id && d.answers[c.id] === "Exclude",
          ) &&
          !excluded.has(subject(i.title)),
      )
      .map(
        (i) => "- [" + (i.done ? "x" : " ") + "] " + i.title + " " + i.detail,
      ),
    ...d.cards
      .filter(
        (c) =>
          c.kind === "binary" &&
          d.answers[c.id] === "Include" &&
          !d.items.some(
            (i) => i.id === c.item && excluded.has(subject(i.title)),
          ),
      )
      .map(
        (c) =>
          "- [ ] " +
          c.question +
          (confirmed ? "" : " (pending joint approval)"),
      ),
  ].join("\n");
}
export const questions = (p: Project, limit = 5) => {
  const pending = p.draft.cards.filter((c) => p.state.pending.includes(c.id));
  const clarifications = pending.filter((c) => c.kind !== "binary");
  const list = clarifications.length ? clarifications : pending;
  return list
    .slice(0, limit)
    .map((c) => "• " + c.question)
    .join("\n");
};
export const whatsappShareUrl = (title: string, link: string) =>
  "https://wa.me/?text=" +
  encodeURIComponent(
    `Please review features for ${title || "this project"}: ${link}`,
  );
export function storeShareUrl(pid: string, url: string) {
  try {
    if (url) sessionStorage.setItem("br_share_" + pid, url);
    else sessionStorage.removeItem("br_share_" + pid);
  } catch {
    /* ignore storage limits */
  }
}
export function readShareUrl(pid: string) {
  try {
    return sessionStorage.getItem("br_share_" + pid) || "";
  } catch {
    return "";
  }
}
