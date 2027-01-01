"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, useRef } from "react";
import {
  Activity,
  ArrowRight,
  Check,
  CloudOff,
  Folder,
  ListChecks,
  Save,
  ScanText,
  ClipboardCheck,
  MessagesSquare,
  FileText,
  History as HistoryIcon,
  SlidersHorizontal,
  Users,
  Calculator,
} from "lucide-react";
import { subscribeProjectEvents, watch } from "../lib/realtime";
import {
  api,
  Draft,
  InstantShareResult,
  Project,
  UserState,
  Write,
  uid,
  checklist,
  readShareUrl,
  storeShareUrl,
} from "../lib/api";
import { Brand, CopyButton, Modal } from "../components/Common";
import Composer from "./Composer";
import { Account, Dashboard } from "./Account";
import { Editor } from "./Editor";
import { FeaturesReview } from "./FeaturesReview";
import { LiveDashboard } from "./LiveDashboard";
import { Builder, Portal } from "./Review";
import { Discussion, Document, History } from "./Scope";
import { Team, Planner } from "./ProjectTools";

const tabIcons: Record<string, typeof FileText> = {
  features: ListChecks,
  dashboard: Activity,
  team: Users,
  planner: Calculator,
  analysis: ScanText,
  review: ClipboardCheck,
  discussions: MessagesSquare,
  brief: FileText,
  versions: HistoryIcon,
};

const ADVANCED_TABS = new Set([
  "analysis",
  "review",
  "discussions",
  "versions",
  "planner",
  "team",
]);

export default function Workspace() {
  const router = useRouter();
  const [page, route] = useState(""),
    [user, setUser] = useState<UserState>({
      email: "",
      remote: false,
      guest: false,
      guest_expires: null,
      storage: "sqlite",
    }),
    [busy, work] = useState(false),
    [p, set] = useState<Project>(),
    [list, load] = useState<Project[]>([]),
    [error, fail] = useState(""),
    [login, sign] = useState(false),
    [notice, note] = useState(""),
    [tab, go] = useState("features"),
    [stale, current] = useState<Project>(),
    [shareUrl, setShareUrl] = useState(""),
    [showAdvanced, setShowAdvanced] = useState(false),
    [liveConnected, setLiveConnected] = useState(true);
  const [canRetry, recover] = useState(false);
  const retry = useRef<() => void>(null),
    lock = useRef(false),
    version = useRef(0);
  const client = page === "review",
    id = p?.id,
    activeShareUrl = id ? shareUrl || readShareUrl(id) : "";

  const receive = (r: Project) => {
    version.current = r.rev;
    set((previous) => ({
      ...r,
      role: r.role ?? (previous?.id === r.id ? previous?.role : undefined),
      guest: r.guest ?? (previous?.id === r.id ? previous?.guest : undefined),
      guest_expires:
        r.guest_expires ??
        (previous?.id === r.id ? previous?.guest_expires : undefined),
      dashboard:
        r.dashboard ??
        (previous?.id === r.id ? previous?.dashboard : undefined),
    }));
  };

  useEffect(() => {
    let cancelled = false;
    // Opening another fragment invitation in this tab doesn't remount the page.
    const replaceReview = () => {
      if (location.pathname === "/review" && location.hash.length > 1)
        location.reload();
    };
    window.addEventListener("hashchange", replaceReview);
    async function init() {
      const [, path, pid, part] = location.pathname.split("/");
      if (path === "review") {
        const token = location.hash.slice(1) || pid;
        if (token) {
          sessionStorage.removeItem("review");
          sessionStorage.exchange = token;
          history.replaceState(null, "", "/review");
        }
        const key = sessionStorage.exchange;
        const data = await api<Project>(
          "/public/reviews" + (key ? "/exchange" : ""),
          key ? { token: key } : undefined,
        );
        if (cancelled) return;
        if (data.session) {
          sessionStorage.review = data.session;
          sessionStorage.removeItem("exchange");
        }
        if (!cancelled) {
          route(path);
          receive(data);
          note(key ? "Private review" : "Restored session");
        }
        return;
      }
      const u = await api<UserState>("/me");
      if (cancelled) return;
      const dashboard = [
        "projects",
        "reviews",
        "discussions",
        "settings",
        "dashboard",
      ].includes(path);
      setUser(u);
      if (path === "projects" && pid && pid !== "new") {
        const loaded = await api<Project>("/projects/" + pid);
        if (cancelled) return;
        receive(loaded);
        const initialTab =
          part || (loaded.review ? "dashboard" : "features");
        go(initialTab);
        if (ADVANCED_TABS.has(initialTab)) setShowAdvanced(true);
      } else if (
        dashboard &&
        !pid &&
        (u.email || (u.guest && path !== "settings"))
      ) {
        load(await api<Project[]>("/projects"));
      }
      // Restore an unpersisted pre-share draft across page refresh if present
      if ((!path || path === "projects") && (!pid || pid === "new")) {
        try {
          const savedDraft = sessionStorage.getItem("br_temp_draft");
          const navEntry = performance.getEntriesByType?.(
            "navigation",
          )?.[0] as PerformanceNavigationTiming | undefined;
          if (savedDraft && navEntry?.type === "reload") {
            const parsed = JSON.parse(savedDraft) as Project;
            receive(parsed);
            go(parsed.draft?.mode === "Manual" ? "analysis" : "features");
          } else if (navEntry?.type !== "reload") {
            sessionStorage.removeItem("br_temp_draft");
          }
        } catch {
          /* ignore */
        }
      }
      route(pid === "new" ? "new" : path || "home");
    }
    init().catch((e) => {
      if (!cancelled) {
        fail(e.message);
        route("failed");
      }
    });
    return () => {
      cancelled = true;
      window.removeEventListener("hashchange", replaceReview);
    };
  }, []);

  useEffect(() => {
    if (!id && !client) return;
    let cancelled = false,
      timer: ReturnType<typeof setTimeout>,
      delay = 2500;
    const poll = async () => {
      if (cancelled) return;
      try {
        if (!lock.current) {
          const r = await api<Project>(
            client ? "/public/reviews" : "/projects/" + id,
          );
          if (cancelled) return;
          if (
            !lock.current &&
            (r.rev > version.current || r.role !== p?.role)
          ) {
            receive(r);
            note("Updated just now");
          }
          setLiveConnected(true);
          delay = id ? 4500 : 2500;
          note((s) => (s.startsWith("Offline") ? "Reconnected" : s));
        }
      } catch (e) {
        if (cancelled) return;
        const err = e as Error & { status: number };
        if ([401, 403, 404, 410].includes(err.status)) {
          if (err.status === 401 && !client) {
            sign(true);
            fail(err.message);
            timer = setTimeout(poll, 10000);
            return;
          }
          set(undefined);
          fail(err.message);
          route("failed");
          return;
        }
        setLiveConnected(false);
        delay = Math.min(20000, delay * 2);
        note("Offline · reconnecting…");
      }
      if (!cancelled) timer = setTimeout(poll, delay);
    };
    timer = setTimeout(poll, delay);
    const stopSupa = id
      ? watch(id, () => {
          clearTimeout(timer);
          void poll();
        })
      : undefined;
    const stopSse = id
      ? subscribeProjectEvents(
          id,
          version.current,
          (summary) => {
            if (cancelled) return;
            set((prev) =>
              prev && prev.id === id ? { ...prev, dashboard: summary } : prev,
            );
            if (!lock.current && summary.rev > version.current) {
              clearTimeout(timer);
              void poll();
            }
          },
          (live) => {
            if (!cancelled) setLiveConnected(live);
          },
        )
      : undefined;
    return () => {
      cancelled = true;
      stopSupa?.();
      stopSse?.();
      clearTimeout(timer);
    };
  }, [client, id, p?.role]);

  async function run<T>(fn: () => Promise<T>): Promise<T | undefined> {
    if (lock.current) return;
    lock.current = true;
    work(true);
    fail("");
    recover(false);
    retry.current = null;
    try {
      return await fn();
    } catch (e) {
      const err = e as Error & { current?: Project; status?: number };
      fail(err.message);
      current(err.current);
      if (!err.status || err.status >= 429) {
        retry.current = () => {
          void run(fn);
        };
        recover(true);
      }
      if (err.status === 401 && !client) sign(true);
    } finally {
      lock.current = false;
      work(false);
    }
  }

  const write: Write = async (op, data = {}) => {
    const body = { rev: p?.rev || 0, key: uid(), ...data };
    return run(async () => {
      let r: Project;
      if (op === "save") {
        if (!user.email && !user.guest) {
          const g = await api<{ guest: boolean; expires_at: number }>(
            "/guest/session",
            {},
          );
          setUser((u) => ({
            ...u,
            guest: g.guest,
            guest_expires: g.expires_at,
          }));
        }
        r = await api<Project>("/projects", body);
        try {
          sessionStorage.removeItem("br_temp_draft");
        } catch {
          /* ignore */
        }
        router.push("/projects/" + r.id + "/" + tab);
      } else if (!client && !p?.id) {
        const draft = data.draft as Draft;
        draft.items = draft.items.map((i) => {
          const old = p?.draft.items.find((o) => o.id === i.id);
          return old?.evidence &&
            (old.title !== i.title ||
              old.detail !== i.detail ||
              old.section !== i.section ||
              old.classification !== i.classification)
            ? {
                ...i,
                evidence: null,
                previous: [...old.previous, old.evidence],
                origin: "Developer entry",
                verification: "Human verified",
              }
            : i;
        });
        const calculated = await api<
          Pick<Project, "state" | "rows"> & { answers: Draft["answers"] }
        >("/calculate", draft);
        r = {
          ...p!,
          draft: { ...draft, answers: calculated.answers },
          state: calculated.state,
          rows: calculated.rows,
        };
        try {
          sessionStorage.setItem("br_temp_draft", JSON.stringify(r));
        } catch {
          /* ignore */
        }
      } else {
        r = await api<Project>(
          (client ? "/public/reviews/" : "/projects/" + p?.id + "/") + op,
          body,
        );
        if (op === "revoke" && p?.id) {
          storeShareUrl(p.id, "");
          setShareUrl("");
        }
        if (op === "reviews" && r.token && p?.id) {
          const url = location.origin + "/review#" + r.token;
          storeShareUrl(p.id, url);
          setShareUrl(url);
        }
      }
      receive(r);
      note(r.id || client ? "Saved" : "Temporary draft");
      return r;
    });
  };

  async function ensureGuestSession() {
    if (user.email || user.guest) return;
    const g = await api<{ guest: boolean; expires_at: number }>(
      "/guest/session",
      {},
    );
    setUser((u) => ({ ...u, guest: g.guest, guest_expires: g.expires_at }));
  }

  async function handleInstantShare(cardIds: string[]) {
    if (!cardIds.length || !p) return;
    await run(async () => {
      await ensureGuestSession();
      const syncedCards = p.draft.cards.map((c) => ({
        ...c,
        selected: cardIds.includes(c.id),
      }));
      const nextDraft: Draft = { ...p.draft, cards: syncedCards };
      if (!p.id) {
        const res = await api<InstantShareResult>("/projects/instant-share", {
          key: uid(),
          draft: nextDraft,
          card_ids: cardIds,
          days: 7,
        });
        try {
          sessionStorage.removeItem("br_temp_draft");
        } catch {
          /* ignore */
        }
        if (res.token) {
          const url = location.origin + "/review#" + res.token;
          storeShareUrl(res.project.id, url);
          setShareUrl(url);
        }
        receive(res.project);
        go("dashboard");
        note("Shareable link ready");
        router.push("/projects/" + res.project.id + "/dashboard");
        return;
      }
      let currentProject = p;
      const changedSelection =
        JSON.stringify(p.draft.cards.map((c) => c.selected)) !==
        JSON.stringify(syncedCards.map((c) => c.selected));
      if (changedSelection) {
        currentProject = await api<Project>(
          "/projects/" + p.id + "/requirements",
          {
            rev: p.rev,
            key: uid(),
            draft: nextDraft,
          },
        );
      }
      const created = await api<Project>(
        "/projects/" + currentProject.id + "/review-sessions",
        {
          rev: currentProject.rev,
          key: uid(),
          card_ids: cardIds,
          expires_in_days: 7,
        },
      );
      if (created.token) {
        const url = location.origin + "/review#" + created.token;
        storeShareUrl(currentProject.id, url);
        setShareUrl(url);
      }
      receive({ ...currentProject, ...created });
      go("dashboard");
      note("Shareable link ready");
      history.replaceState(
        null,
        "",
        "/projects/" + currentProject.id + "/dashboard",
      );
    });
  }

  async function handleRegenerate() {
    if (!p) return;
    await run(async () => {
      if (p.id) {
        const regenerated = await api<Project>(
          "/projects/" + p.id + "/regenerate",
          {
            rev: p.rev,
            key: uid(),
          },
        );
        receive(regenerated);
        note("Features regenerated");
        return;
      }
      if (!p.draft.sources.length) return;
      const fresh = await api<Draft>("/analyze", {
        text: p.draft.sources[0].text,
        title: p.draft.title,
        client: p.draft.client,
        manual: false,
      });
      const customCards = p.draft.cards.filter(
        (c) => c.source_type === "custom",
      );
      const customTitles = new Set(
        customCards.map((c) => c.question.trim().toLowerCase()),
      );
      fresh.cards = [
        ...fresh.cards.filter(
          (c) => !customTitles.has(c.question.trim().toLowerCase()),
        ),
        ...customCards,
      ];
      const result = await api<Project>("/calculate", fresh);
      const next: Project = {
        ...p,
        ...result,
        draft: fresh,
      };
      try {
        sessionStorage.setItem("br_temp_draft", JSON.stringify(next));
      } catch {
        /* ignore */
      }
      receive(next);
      note("Features regenerated");
    });
  }

  function jump(name: string) {
    go(name);
    if (ADVANCED_TABS.has(name)) setShowAdvanced(true);
    if (id) history.replaceState(null, "", "/projects/" + id + "/" + name);
    window.scrollTo(0, 0);
  }

  const viewer = p?.role === "viewer";
  const activeTab =
    viewer && !["team", "planner"].includes(tab) ? "brief" : tab;
  const props = { p: p!, write, busy };
  const advancedOpen = showAdvanced || ADVANCED_TABS.has(activeTab);

  const auth = (
    <Account
      mode={["register", "reset"].includes(page) ? page : "login"}
      remote={user.remote}
      done={async (email) => {
        try {
          const refreshed = await api<UserState>("/me");
          setUser({ ...refreshed, email: refreshed.email || email });
        } catch {
          setUser({ ...user, email, guest: false, guest_expires: null });
        }
        if (p?.id) {
          try {
            receive(await api<Project>("/projects/" + p.id));
          } catch {
            /* keep existing view */
          }
          sign(false);
          fail("");
          note("Saved to your account");
        } else if (p) {
          sign(false);
          fail("");
        } else {
          router.push("/dashboard");
        }
      }}
    />
  );

  const primaryNav = viewer
    ? { brief: "Brief", planner: "Budget", team: "Team" }
    : id
      ? {
          features: "Features",
          dashboard: "Dashboard",
          brief: "Brief",
        }
      : { features: "Features", analysis: "Analysis", brief: "Brief" };

  const secondaryNav =
    !viewer && id
      ? {
          analysis: "Analysis",
          review: "Review",
          discussions: "Discussion",
          versions: "History",
          planner: "Budget",
          team: "Team",
        }
      : {};

  return (
    <>
      {error && (p || !["home", "new"].includes(page)) && (
        <div className="toast error" role="alert">
          <CloudOff /> {error}{" "}
          {canRetry && <button onClick={() => retry.current?.()}>Retry</button>}
          {stale && (
            <button
              onClick={() => {
                receive(stale);
                current(undefined);
                fail("");
              }}
            >
              Load current version
            </button>
          )}
          <button onClick={() => fail("")}>Dismiss</button>
        </div>
      )}
      {login && (
        <Modal
          title={p?.id ? "Save your workspace permanently" : "Sign in"}
          close={() => sign(false)}
        >
          {auth}
        </Modal>
      )}
      {!page ? (
        <p className="center">Opening workspace…</p>
      ) : page === "failed" ? (
        <section className="center">
          <Brand />
          <p>{error || "Unable to open this page."}</p>
          <button onClick={() => location.reload()}>Retry</button>
          <Link href="/login" className="btn">
            Sign in
          </Link>
        </section>
      ) : client && p ? (
        <main className="portal">
          <Brand />
          <small role="status">{busy ? "Saving…" : notice}</small>
          <Portal {...props} />
        </main>
      ) : p ? (
        <>
          <div role="banner" className="workspaceTop">
            <div className="row">
              <div className="inline">
                <span
                  onClick={() => {
                    try {
                      sessionStorage.removeItem("br_temp_draft");
                    } catch {
                      /* ignore */
                    }
                  }}
                >
                  <Brand />
                </span>
                {(id || user.email || user.guest) && (
                  <Link href="/projects" className="btn">
                    <Folder />
                    Projects
                  </Link>
                )}
                <small role="status">
                  {busy
                    ? "Working…"
                    : notice ||
                      (p.guest
                        ? "Guest workspace"
                        : id
                          ? "Saved"
                          : "Ready to review")}
                </small>
              </div>
              <div className="inline">
                <CopyButton
                  label="Copy checklist"
                  value={checklist(p.draft, p.status === "Confirmed")}
                />
                {viewer ? (
                  <small>View only</small>
                ) : id ? (
                  activeTab !== "features" &&
                  activeTab !== "dashboard" && (
                    <button
                      className="primary"
                      onClick={() => jump(p.review ? "dashboard" : "review")}
                    >
                      Ask the client
                      <ArrowRight />
                    </button>
                  )
                ) : activeTab === "analysis" ? (
                  <button
                    className={user.email ? "primary" : "border"}
                    disabled={busy}
                    onClick={() => write("save", { draft: p.draft })}
                  >
                    <Save />
                    Save project
                  </button>
                ) : !user.email ? (
                  <button
                    type="button"
                    className="border"
                    onClick={() => sign(true)}
                  >
                    Sign in
                  </button>
                ) : null}
              </div>
            </div>
            <div className="row">
              <h1>{p.draft.title}</h1>
              <nav className="inline">
                {Object.entries(primaryNav).map(([k, v]) => {
                  const Icon = tabIcons[k];
                  return (
                    <button
                      key={k}
                      aria-pressed={activeTab === k}
                      onClick={() => jump(k)}
                    >
                      <Icon aria-hidden />
                      {v}
                    </button>
                  );
                })}
                {Object.keys(secondaryNav).length > 0 && (
                  <>
                    <button
                      type="button"
                      aria-expanded={advancedOpen}
                      onClick={() => setShowAdvanced((v) => !v)}
                    >
                      <SlidersHorizontal aria-hidden />
                      More tools
                    </button>
                    {advancedOpen &&
                      Object.entries(secondaryNav).map(([k, v]) => {
                        const Icon = tabIcons[k];
                        return (
                          <button
                            key={k}
                            aria-pressed={activeTab === k}
                            onClick={() => jump(k)}
                          >
                            <Icon aria-hidden />
                            {v}
                          </button>
                        );
                      })}
                  </>
                )}
              </nav>
            </div>
          </div>
          <main className="work" data-panel={activeTab}>
            {(!user.email || user.email.endsWith("@guest.invalid")) &&
              activeTab !== "features" &&
              activeTab !== "dashboard" && (
                <small style={{ gridColumn: "1 / -1" }}>
                  {p.guest || user.email.endsWith("@guest.invalid")
                    ? "Guest workspace · Access lasts up to 7 days in this browser. "
                    : "Save or review without an account. Guest access lasts 7 days in this browser. "}
                  {!user.email && (
                    <button
                      className="link"
                      onClick={() => sign(true)}
                      disabled={busy}
                    >
                      Sign in to use an existing account
                    </button>
                  )}
                </small>
              )}
            {id && activeTab === "team" ? (
              <Team p={p} />
            ) : id && activeTab === "planner" ? (
              <Planner key={p.rev} p={p} />
            ) : activeTab === "brief" ? (
              <Document
                {...props}
                signed={!!user.email}
                onOpenTab={(next) => jump(next)}
              />
            ) : id && activeTab === "dashboard" ? (
              <LiveDashboard
                {...props}
                signed={!!user.email}
                liveConnected={liveConnected}
                shareUrl={activeShareUrl}
                onNewLink={() =>
                  handleInstantShare(
                    p.review?.ids?.length
                      ? p.review.ids
                      : p.draft.cards
                          .filter((c) => c.selected || c.kind === "binary")
                          .slice(0, 25)
                          .map((c) => c.id),
                  )
                }
                onOpenTab={(next) => jump(next)}
                onOpenSignIn={() => sign(true)}
              />
            ) : activeTab === "features" ? (
              <FeaturesReview
                {...props}
                signed={!!user.email}
                storageDisabled={user.storage === "disabled"}
                shareUrl={activeShareUrl}
                onShare={handleInstantShare}
                onRegenerate={handleRegenerate}
                onOpenDashboard={() => jump("dashboard")}
                onOpenTab={(next) => jump(next)}
                onOpenSignIn={() => sign(true)}
              />
            ) : tab === "review" ? (
              <Builder {...props} />
            ) : tab === "versions" ? (
              <History {...props} />
            ) : tab === "discussions" ? (
              <Discussion {...props} />
            ) : (
              <Editor {...props} />
            )}
          </main>
        </>
      ) : ["home", "new"].includes(page) ? (
        <Composer
          signed={!!user.email}
          guest={!!user.guest}
          example={
            typeof window !== "undefined" && location.search.includes("example")
          }
          busy={busy}
          error={error}
          start={(body) =>
            run(async () => {
              const isManual = Boolean((body as { manual?: boolean }).manual);
              const draft = await api<Draft>("/analyze", body);
              const result = await api<Project>("/calculate", draft);
              const next: Project = {
                ...result,
                draft,
                rev: 0,
                versions: [],
                history: [],
                changes: [],
                threads: [],
              };
              try {
                sessionStorage.setItem("br_temp_draft", JSON.stringify(next));
              } catch {
                /* ignore */
              }
              go(isManual ? "analysis" : "features");
              receive(next);
              window.scrollTo(0, 0);
            })
          }
        />
      ) : (!user.email &&
          !(
            user.guest &&
            ["projects", "reviews", "discussions", "dashboard"].includes(page)
          )) ||
        page === "reset" ? (
        <main className="center paper accountSheet">
          <Brand />
          {auth}
        </main>
      ) : ["login", "register"].includes(page) ? (
        <main className="center">
          <Check /> Signed in{" "}
          <Link className="btn primary" href="/projects">
            Open projects
          </Link>
        </main>
      ) : (
        <Dashboard
          list={list}
          email={user.email}
          guest={!!user.guest}
          page={page}
          onOpenSignIn={() => sign(true)}
        />
      )}
    </>
  );
}
