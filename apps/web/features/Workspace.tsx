"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, useRef } from "react";
import {
  ArrowRight,
  Check,
  CloudOff,
  Folder,
  Save,
  ScanText,
  ClipboardCheck,
  MessagesSquare,
  FileText,
  History as HistoryIcon,
  Users,
  Calculator,
} from "lucide-react";
import { watch } from "../lib/realtime";
import { api, Draft, Project, Write, uid, checklist } from "../lib/api";
import { Brand, CopyButton, Modal } from "../components/Common";
import Composer from "./Composer";
import { Account, Dashboard } from "./Account";
import { Editor } from "./Editor";
import { Builder, Portal } from "./Review";
import { Discussion, Document, History } from "./Scope";
import { Team, Planner } from "./ProjectTools";

const tabIcons: Record<string, typeof FileText> = {
  team: Users,
  planner: Calculator,
  analysis: ScanText,
  review: ClipboardCheck,
  discussions: MessagesSquare,
  brief: FileText,
  versions: HistoryIcon,
};
export default function Workspace() {
  const router = useRouter();
  const [page, route] = useState(""),
    [user, setUser] = useState({ email: "", remote: false }),
    [busy, work] = useState(false),
    [p, set] = useState<Project>(),
    [list, load] = useState<Project[]>([]),
    [error, fail] = useState(""),
    [login, sign] = useState(false),
    [notice, note] = useState(""),
    [tab, go] = useState("analysis"),
    [stale, current] = useState<Project>();
  const [canRetry, recover] = useState(false);
  const retry = useRef<() => void>(null),
    lock = useRef(false),
    version = useRef(0);
  const client = page === "review",
    id = p?.id;
  const receive = (r: Project) => {
    version.current = r.rev;
    set((previous) =>
      previous?.id === r.id && !r.role ? { ...r, role: previous?.role } : r,
    );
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
      const u = await api<typeof user>("/me");
      if (cancelled) return;
      const dashboard = [
        "projects",
        "reviews",
        "discussions",
        "settings",
        "dashboard",
      ].includes(path);
      if (!u.email && dashboard && (!pid || pid === "new")) {
        const session = await api<{ email: string }>("/auth/guest", {});
        if (cancelled) return;
        u.email = session.email;
      }
      setUser(u);
      if (path === "projects" && pid && pid !== "new") {
        receive(await api<Project>("/projects/" + pid));
        go(part || "analysis");
      } else if (dashboard && !pid && u.email)
        load(await api<Project[]>("/projects"));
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
          delay = 2500;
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
        delay = Math.min(20000, delay * 2);
        note("Offline · reconnecting…");
      }
      if (!cancelled) timer = setTimeout(poll, delay);
    };
    timer = setTimeout(poll, delay);
    const stop = id
      ? watch(id, () => {
          clearTimeout(timer);
          void poll();
        })
      : undefined;
    return () => {
      cancelled = true;
      stop?.();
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
      if (op === "save" || op === "guestReview") {
        if (!user.email) {
          const session = await api<{ email: string }>("/auth/guest", {});
          setUser({ ...user, email: session.email });
        }
        r = await api<Project>("/projects", body);
        const destination = op === "guestReview" ? "review" : tab;
        go(destination);
        router.push("/projects/" + r.id + "/" + destination);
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
      } else
        r = await api<Project>(
          (client ? "/public/reviews/" : "/projects/" + p?.id + "/") + op,
          body,
        );
      receive(r);
      note(r.id || client ? "Saved" : "Temporary draft");
      return r;
    });
  };
  function jump(name: string) {
    go(name);
    if (id) history.replaceState(null, "", "/projects/" + id + "/" + name);
    window.scrollTo(0, 0);
  }
  const viewer = p?.role === "viewer";
  const activeTab =
    viewer && !["team", "planner"].includes(tab) ? "brief" : tab;
  const props = { p: p!, write, busy };
  const auth = (
    <Account
      mode={["register", "reset"].includes(page) ? page : "login"}
      remote={user.remote}
      done={(email) => {
        if (p) {
          setUser({ ...user, email });
          sign(false);
          fail("");
        } else router.push("/dashboard");
      }}
    />
  );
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
        <Modal title="Keep your draft" close={() => sign(false)}>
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
                <Brand />
                {id && (
                  <Link href="/projects" className="btn">
                    <Folder />
                    Projects
                  </Link>
                )}
                <small role="status">
                  {busy
                    ? "Working…"
                    : notice || (id ? "Saved" : "Temporary draft")}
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
                  <button className="primary" onClick={() => jump("review")}>
                    Ask the client
                    <ArrowRight />
                  </button>
                ) : (
                  <button
                    className={user.email ? "primary" : "border"}
                    disabled={busy}
                    onClick={() => write("save", { draft: p.draft })}
                  >
                    <Save />
                    Save project
                  </button>
                )}
                {!id && !user.email && (
                  <button
                    className="primary"
                    disabled={busy}
                    onClick={() => write("guestReview", { draft: p.draft })}
                  >
                    Review as guest <ArrowRight />
                  </button>
                )}
              </div>
            </div>
            <div className="row">
              <h1>{p.draft.title}</h1>
              <nav className="inline">
                {Object.entries(
                  viewer
                    ? { brief: "Brief", planner: "Budget", team: "Team" }
                    : id
                      ? {
                          analysis: "Analysis",
                          review: "Review",
                          discussions: "Discussion",
                          brief: "Brief",
                          versions: "History",
                          planner: "Budget",
                          team: "Team",
                        }
                      : { analysis: "Analysis", brief: "Brief" },
                ).map(([k, v]) => {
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
              </nav>
            </div>
          </div>
          <main className="work" data-panel={activeTab}>
            {(!user.email || user.email.endsWith("@guest.invalid")) && (
              <small style={{ gridColumn: "1 / -1" }}>
                {user.email
                  ? "Guest workspace · Access lasts up to 7 days in this browser. Signing out clears your access."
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
              <Document {...props} />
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
          example={
            typeof window !== "undefined" && location.search.includes("example")
          }
          busy={busy}
          error={error}
          start={(body) =>
            run(async () => {
              const draft = await api<Draft>("/analyze", body);
              const result = await api<Project>("/calculate", draft);
              receive({
                ...result,
                draft,
                rev: 0,
                versions: [],
                history: [],
                changes: [],
                threads: [],
              });
              window.scrollTo(0, 0);
            })
          }
        />
      ) : !user.email || page === "reset" ? (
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
        <Dashboard list={list} email={user.email} page={page} />
      )}
    </>
  );
}
