"use client";
import { useState as state, useEffect as effect, useRef as ref } from "react";
import { QRCodeSVG } from "qrcode.react";
import {
  ArrowRight,
  ArrowLeft,
  Copy,
  Check,
  X,
  Plus,
  Link2,
  ChevronRight,
  FileText,
  Feather,
  Settings2,
  MessageCircle,
  Undo,
  Clock,
  Globe,
  Trash2,
  ShieldCheck,
  PanelLeft,
  Download,
  Send,
  ShoppingBag,
  Coffee,
  Smartphone,
  BriefcaseBusiness,
  PenLine,
  Layers,
  RotateCw,
  Printer,
  Clipboard,
  Mail,
  CheckCircle2,
  AlertTriangle,
} from "lucide-react";
type Row = Record<string, any>;
const examples = [
  [
    "Online store",
    "I need a modern online store with UPI payments. My budget is ₹20,000. Can we launch soon? I will provide product photographs. Don’t include a mobile app.",
  ],
  [
    "Restaurant",
    "We need a restaurant website with a homepage, menu page and gallery. Customers should book tables online. We will supply photos. Budget ₹30,000. Launch by 15 January 2027. No online payments.",
  ],
  [
    "Mobile app",
    "Build a simple Android app with customer accounts and order history. No database. We have INR 50,000. It must be ready within two weeks.",
  ],
];
const statuses = ["Confirmed", "Unclear", "Missing", "Suggested", "Excluded"];
const money = (d: Row, n: any) =>
  n == null
    ? "To be confirmed"
    : (d.currency === "INR" ? "₹" : (d.currency || "") + " ") +
      Number(n).toLocaleString("en-IN");
const active = (d: Row) =>
  d.items.filter(
    (i: Row) => !i.depends || d.answers[i.depends]?.action === "Yes",
  );
const questions = (d: Row) =>
  active(d)
    .filter((i: Row) => i.question && i.share)
    .sort((x: Row, y: Row) => y.priority - x.priority);
const promptList = (d: Row) =>
  questions(d)
    .filter((i: Row) => d.summary.pending.includes(i.id))
    .map((i: Row, n: number) => n + 1 + ". " + i.question)
    .join("\n");
const date = (t: number) => new Date(t * 1000).toLocaleString();
function download(name: string, body: string) {
  let a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([body], { type: "text/plain" }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
let token = "";
async function api(path: string, body?: any) {
  const res = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    headers: {
      "x-brief": "1",
      "x-review": token,
      "content-type": "application/json",
    },
    body: body ? JSON.stringify(body) : undefined,
    cache: "no-store",
  });
  const data = await res.json();
  if (!res.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : "Check the input and try again.",
    );
  return data;
}
function Brand() {
  return (
    <a className="brand" href="#">
      <span>
        <Feather size={23} />
      </span>
      BriefReady
    </a>
  );
}
function Art() {
  return (
    <svg className="art" viewBox="0 0 250 125" aria-hidden="true">
      <path
        d="M10 85 C110 147 134 21 68 59 S70 142 154 62"
        fill="none"
        stroke="#9886d9"
        strokeDasharray="5 5"
        strokeWidth="2"
      />
      <path
        d="M105 40 L230 9 L181 96 L156 66 L137 90 L138 57Z"
        fill="#d8ceff"
        stroke="#342761"
        strokeWidth="2.5"
        strokeLinejoin="round"
      />
      <path
        d="M138 57L230 9 156 66 137 90Z"
        fill="#8d73e5"
        stroke="#342761"
        strokeWidth="2"
      />
      <path
        d="M156 66L230 9 181 96Z"
        fill="#ab93ff"
        stroke="#342761"
        strokeWidth="2"
      />
      <path
        d="M91 9l3 10 10 3-10 3-3 10-3-10-10-3 10-3zM211 79l3 9 9 3-9 3-3 9-3-9-9-3 9-3z"
        fill="#f6bd49"
        stroke="#553f18"
        strokeWidth="1.5"
      />
    </svg>
  );
}
export default function Page() {
  let [me, M] = state<Row>({ projects: [] }),
    [d, D] = state<Row | null>(null),
    [route, R] = state(""),
    [modal, O] = state(""),
    [toast, T] = state(""),
    [busy, B] = state(false),
    [error, E] = state(""),
    [section, S] = state("Review"),
    [title, H] = state(""),
    [source, U] = state(""),
    [ai, A] = state(false),
    [listing, L] = state(false),
    [market, K] = state<Row[]>([]),
    [passed, setPassed] = state<string[]>([]),
    [item, I] = state<Row>({}),
    [quote, Q] = state(""),
    [link, W] = state(""),
    [menu, G] = state(false),
    [filter, F] = state("All"),
    [changes, C] = state<Row[]>([]),
    [batch, Z] = state(0);
  let timer = ref<any>(null),
    version = ref(0);
  const say = (x: string) => {
    T(x);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => T(""), 3800);
  };
  const copy = async (x: string) => {
    if (!x) return say("Nothing to copy yet");
    try {
      await navigator.clipboard.writeText(x);
      say("Copied to clipboard");
    } catch {
      window.prompt("Copy this text", x);
    }
  };
  async function work(fn: () => Promise<any>) {
    B(true);
    try {
      await fn();
      return true;
    } catch (e: any) {
      say(e.message);
      return false;
    } finally {
      B(false);
    }
  }
  function home() {
    S("Review");
    F("All");
    G(false);
    U("");
    H("");
    L(false);
    window.location.hash = "";
  }
  function open(x: string) {
    location.hash = x;
    G(false);
  }
  async function refresh(id: string) {
    const p = await api("p/" + id);
    if (version.current <= p.rev) {
      version.current = p.rev;
      D(p);
    }
    return p;
  }
  effect(() => {
    async function load() {
      let [loc, id, key] = location.hash.slice(1).split("/");
      token = loc === "review" ? key || "" : "";
      R(loc);
      E("");
      D(null);
      O("");
      S("Review");
      C([]);
      Q("");
      F("All");
      W("");
      G(false);
      Z(0);
      version.current = 0;
      try {
        if (!token) M(await api("me"));
        if (loc === "market") K(await api("market"));
        if (id) {
          await refresh(id);
          W(sessionStorage.getItem(id) || "");
        }
      } catch (e: any) {
        E(e.message);
      }
    }
    load();
    addEventListener("hashchange", load);
    return () => removeEventListener("hashchange", load);
  }, []);
  effect(() => {
    if (route === "market") {
      const interval = setInterval(
        () =>
          api("market")
            .then((live: Row[]) => K(live))
            .catch(() => {}),
        3000,
      );
      return () => clearInterval(interval);
    }
    if (!d || modal || busy) return;
    let alive = true;
    let handle = setInterval(async () => {
      try {
        let p = await api("p/" + d.id);
        if (alive && p.rev > version.current) {
          D(p);
          version.current = p.rev;
        }
      } catch (e: any) {
        if (alive && /expired|denied|unavailable/.test(e.message)) {
          D(null);
          E(e.message);
        }
      }
    }, 3000);
    return () => {
      alive = false;
      clearInterval(handle);
    };
  }, [d, modal, busy, route]);
  const write = (action: string, data: Row = {}) =>
    work(async () => {
      if (!d) return;
      const result = await api("p/" + d.id, { action, data, rev: d.rev });
      if (["release", "delete"].includes(action)) {
        home();
        return;
      }
      const updated = await refresh(d.id);
      if (action === "share") {
        let url = location.origin + "/#review/" + d.id + "/" + result.token;
        W(url);
        sessionStorage.setItem(d.id, url);
        O("Share");
      } else {
        if (action === "revoke") {
          W("");
          sessionStorage.removeItem(d.id);
        }
        O("");
        if (action === "save") {
          say("Draft updated");
          Q("");
          F("All");
        }
        if (action === "approve")
          say(
            updated.stage === "Approved"
              ? "Version approved"
              : "Your approval is recorded",
          );
      }
    });
  const save = (patch: Row) => write("save", { ...d, ...patch });
  const edit = (i?: Row) => {
    I(
      i || {
        id: Math.random().toString(36).slice(2),
        label: "",
        status: "Suggested",
        category: "Deliverable",
        kind: "yes",
        cost: 0,
        days: 0,
        question: "",
        quote: "",
        options: [],
        priority: 4,
        share: true,
      },
    );
    O("Edit item");
  };
  const sign = (action: string, email = "", password = "") =>
    work(async () => {
      await api("auth", { action, email, password });
      M(await api("me"));
      O("");
      if (action !== "register") home();
      say(action === "logout" ? "Signed out" : "Workspace connected");
    });
  const start = () =>
    work(async () => {
      let p = await api("create", { title, source, ai, listing });
      U("");
      H("");
      L(false);
      open("project/" + p.id);
    });
  const cards = d ? questions(d) : [],
    owner = d?.role === "owner",
    locked = d?.stage === "Approved",
    side = route === "review" || (d?.role === "customer" && d.assigned);
  function sample(n: number) {
    U(examples[n][1]);
    H(examples[n][0]);
    document.querySelector("textarea")?.focus();
  }
  const dashboard = (
    <>
      <div className="welcome">
        <Art />
        <div className="eyebrow">
          {listing ? "Client marketplace" : "New project"}
        </div>
        <h1>{listing ? "Post a request" : "What’s the brief?"}</h1>
        <p>
          {listing
            ? "Your title and request will be visible to other users. Remove private details first."
            : "Paste a client message to find clear requirements and open questions."}
        </p>
      </div>
      <div className="composer panel">
        <input
          maxLength={100}
          placeholder="Project name (optional)"
          aria-label="Project name"
          value={title}
          onChange={(e) => H(e.target.value)}
        />
        <textarea
          maxLength={15000}
          aria-label="Client request"
          placeholder="Paste the original email, chat or project request here…"
          value={source}
          onChange={(e) => U(e.target.value)}
        />
        <div className="flex">
          <button
            className="sub"
            onClick={() =>
              work(async () =>
                U((await navigator.clipboard.readText()).slice(0, 15000)),
              )
            }
          >
            <Clipboard /> Paste
          </button>
          {source && (
            <button className="sub" onClick={() => U("")}>
              Clear
            </button>
          )}
          <small>{source.length} / 15,000</small>
          <button
            className="primary push"
            disabled={busy || !source.trim()}
            onClick={start}
          >
            {busy
              ? "Working…"
              : listing
                ? "Publish listing"
                : "Analyse request"}{" "}
            <ArrowRight />
          </button>
        </div>
      </div>
      <div className="samples">
        <small>Try an example</small>
        {examples.map(([name], n) => {
          const Icon = [ShoppingBag, Coffee, Smartphone][n];
          return (
            <button key={n} onClick={() => sample(n)}>
              <Icon />
              {name}
            </button>
          );
        })}
      </div>
      <div className="flex privacy">
        <label>
          <input
            type="checkbox"
            checked={ai}
            onChange={(e) => A(e.target.checked)}
          />{" "}
          Use Groq if configured
        </label>
        <button
          className="sub"
          onClick={() =>
            U(
              source.replace(
                /[\w.+-]+@[\w.-]+|\+?\d[\d -]{8,}\d/g,
                "[redacted]",
              ),
            )
          }
        >
          Redact email & phone
        </button>
      </div>
      <small>
        {ai
          ? "This request may be sent to Groq. Check for sensitive information."
          : "Local rules on this server. Review the draft before sharing."}
      </small>
      {me.projects.length > 0 && (
        <div className="recent">
          <div className="flex">
            <h2>Recent projects</h2>
            <button className="sub push" onClick={() => open("projects")}>
              View all <ArrowRight />
            </button>
          </div>
          {projectList(me.projects.slice(0, 4))}
        </div>
      )}
    </>
  );
  function projectList(list: Row[]) {
    return list.map((p) => (
      <a className="project" key={p.id} href={"#project/" + p.id}>
        <FileText />
        <b>{p.title}</b>
        <span className="badge push">{p.stage}</span>
        <ChevronRight />
      </a>
    ));
  }
  const board = (
    <>
      <div className="flex">
        <h1>Opportunities</h1>
        <button
          className="primary push"
          onClick={() => {
            if (!me.email) return O("Register");
            home();
            L(true);
          }}
        >
          Post a request
        </button>
      </div>
      <p>Claim a project to start a private workspace with the client.</p>
      {passed.length > 0 && (
        <button onClick={() => setPassed([])}>Show passed requests</button>
      )}
      {!market.some((p) => !passed.includes(p.id)) && (
        <div className="panel">No open listings yet.</div>
      )}
      {market
        .filter((p) => !passed.includes(p.id))
        .map((p) => (
          <div key={p.id} className="panel">
            <h2>{p.title}</h2>
            <p>{p.source}</p>
            <div className="flex">
              <button onClick={() => setPassed([...passed, p.id])}>Pass</button>
              <button
                className="primary"
                onClick={() => {
                  if (!me.email) return O("Sign in");
                  if (confirm("Reserve this project exclusively?"))
                    work(async () => {
                      await api("p/" + p.id, { action: "claim" });
                      open("project/" + p.id);
                    });
                }}
              >
                Accept project
              </button>
            </div>
          </div>
        ))}
    </>
  );
  function history(p: Row) {
    return (
      <div className="panel">
        <h2>Approved versions</h2>
        {!p.history.length && <p>No mutually approved versions yet.</p>}
        {p.history.map((h: Row) => (
          <details key={h.version}>
            <summary>
              Version {h.version} · {date(h.time)}
            </summary>
            <pre>{h.brief}</pre>
            <button onClick={() => copy(h.brief)}>Copy version</button>
          </details>
        ))}
        {owner && !locked && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              let msg = String(new FormData(e.currentTarget).get("request"));
              work(async () => {
                let res = await api("compare", { source: msg, ai: false });
                C(
                  res.items
                    .filter((i: Row) => i.quote)
                    .map((i: Row) => {
                      let old = p.items.find(
                        (x: Row) =>
                          x.label.toLowerCase() === i.label.toLowerCase(),
                      );
                      let status = old
                        ? p.answers[old.id]?.action || old.status
                        : "New request";
                      return { ...i, old, status };
                    }),
                );
              });
            }}
          >
            <h3>Compare a follow-up</h3>
            <textarea
              name="request"
              required
              placeholder="Paste the new message"
            />
            <button>Compare with current scope</button>
            {changes.map((i: Row) => (
              <div className="project" key={i.id}>
                <b>{i.label}</b>Prior: {i.status}
                <button
                  type="button"
                  onClick={() =>
                    edit({
                      ...i.old,
                      id: i.old?.id || i.id,
                      quote: "",
                      label: i.label,
                      status: "Suggested",
                      kind: "yes",
                      question: "Include " + i.label + " in this revision?",
                      options: [],
                      share: true,
                    })
                  }
                >
                  Propose
                </button>
              </div>
            ))}
          </form>
        )}
      </div>
    );
  }
  function chat(p: Row) {
    return (
      <div className="panel">
        <h2>Project discussion</h2>
        <p>Visible to everyone with access to this review.</p>
        <h3>Meeting agenda</h3>
        {cards
          .filter((i: Row) => p.answers[i.id]?.action === "Discuss")
          .map((i: Row) => (
            <p key={i.id}>{i.question}</p>
          ))}
        {p.messages.map((m: Row, n: number) => (
          <div key={n} className="message">
            <small>
              {m.author} · {date(m.time)}
            </small>
            <pre>{m.text}</pre>
          </div>
        ))}
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            let f = e.currentTarget,
              m = new FormData(f),
              time = String(m.get("time"));
            if (
              await write("message", {
                message: [
                  m.get("topic"),
                  time
                    ? "Proposed meeting: " + new Date(time).toUTCString()
                    : "",
                  m.get("body"),
                ]
                  .filter(Boolean)
                  .join("\n"),
              })
            )
              f.reset();
          }}
        >
          <select name="topic">
            <option value="">General discussion</option>
            {cards.map((i: Row) => (
              <option key={i.id}>{i.question}</option>
            ))}
          </select>
          <textarea
            name="body"
            placeholder="Add a reply or record a meeting outcome"
          />
          <label>
            Suggest meeting time (optional, local)
            <input name="time" type="datetime-local" />
          </label>
          <button disabled={busy} className="primary">
            <Send />
            Send to thread
          </button>
        </form>
      </div>
    );
  }
  function brief(p: Row) {
    return (
      <div className="panel print">
        <div className="flex tools">
          <button onClick={() => copy(p.brief)}>
            <Copy />
            Copy brief
          </button>
          <button
            onClick={() =>
              copy(p.brief.split("## Deliverables")[1]?.split("##")[0] || "")
            }
          >
            Copy checklist
          </button>
          <button onClick={() => download("BriefReady.md", p.brief)}>
            <Download />
            Markdown
          </button>
          <button onClick={() => window.print()}>
            <Printer />
            PDF
          </button>
          {owner && !locked && (
            <button onClick={() => O("Project settings")}>Edit notes</button>
          )}
        </div>
        <pre>{p.brief}</pre>
        {approval(p)}
      </div>
    );
  }
  function approval(p: Row) {
    return (
      <div className="approval">
        <h3>
          {locked ? "Approved version " + p.history.length : "Mutual approval"}
        </h3>
        <p>
          Client {p.client ? "✓" : "pending"} · Developer{" "}
          {p.developer ? "✓" : "pending"}
        </p>
        {locked ? (
          owner && (
            <button onClick={() => write("revise")}>Start revision</button>
          )
        ) : (
          <>
            <p>
              {p.summary.pending.length
                ? "Resolve " +
                  p.summary.pending.length +
                  " open decisions first."
                : !p.submitted
                  ? "Awaiting client submission."
                  : "Review this version before approval."}
            </p>
            <button
              className="primary"
              disabled={
                busy ||
                !p.submitted ||
                p.summary.pending.length > 0 ||
                p.summary.risks.length > 0 ||
                (owner ? p.developer : p.client)
              }
              onClick={() => write("approve")}
            >
              Approve this version
            </button>
          </>
        )}
      </div>
    );
  }
  function stats(p: Row) {
    return (
      <div className="panel">
        <div className="flex">
          <h3>Scope readiness</h3>
          <b className="push purple">{p.summary.readiness}%</b>
        </div>
        <progress value={p.summary.readiness} max="100" />
        <small>
          Resolved items / active items · {p.summary.pending.length} open
        </small>
        <hr />
        {[
          ["Budget", money(p, p.budget)],
          ["Base price", money(p, p.base)],
          ["Add-ons", money(p, p.summary.extra)],
          ["Extra effort", p.summary.days + " days"],
          ["Estimate", money(p, p.summary.total)],
        ].map(([a, b]) => (
          <div className="pair" key={a}>
            <span>{a}</span>
            <b>{b}</b>
          </div>
        ))}
        {p.summary.risks.map((r: string) => (
          <div className="warn" key={r}>
            <AlertTriangle /> {r}
          </div>
        ))}
        {p.summary.proposal?.length > 0 && (
          <p>
            To fit the budget, consider deferring{" "}
            {p.summary.proposal.join(", ")}. No choices have changed.
          </p>
        )}
        {owner && !locked && (
          <button className="wide" onClick={() => O("Project settings")}>
            <Settings2 />
            Edit pricing & notes
          </button>
        )}
      </div>
    );
  }
  function review(p: Row) {
    let idx = quote ? p.source.indexOf(quote) : -1;
    return (
      <div className="grid">
        <div>
          <div className="panel">
            <div className="flex">
              <h3>Original request</h3>
              <small className="push">{p.mode}</small>
            </div>
            <pre>
              {idx === -1 ? (
                p.source
              ) : (
                <>
                  {p.source.slice(0, idx)}
                  <mark>{quote}</mark>
                  {p.source.slice(idx + quote.length)}
                </>
              )}
            </pre>
          </div>
          <div className="panel">
            <div className="flex">
              <h2>Requirements</h2>
              {!locked && (
                <button className="push" onClick={() => edit()}>
                  <Plus />
                  Add item
                </button>
              )}
            </div>
            <div className="tags">
              {["All", ...statuses].map((k) => (
                <button
                  className={filter === k ? "chosen" : ""}
                  onClick={() => F(k)}
                  key={k}
                >
                  {k}{" "}
                  {
                    p.items.filter((i: Row) => k === "All" || i.status === k)
                      .length
                  }
                </button>
              ))}
            </div>
            {p.items
              .filter((i: Row) => filter === "All" || i.status === filter)
              .map((i: Row) => (
                <div className="require" key={i.id}>
                  <div className="flex">
                    <span className={"badge " + i.status}>{i.status}</span>
                    <b>{i.label}</b>
                    {!locked && (
                      <button
                        className="push sub"
                        aria-label={"Edit " + i.label}
                        onClick={() => edit(i)}
                      >
                        <PenLine />
                      </button>
                    )}
                  </div>
                  {i.status === "Confirmed" && !i.quote && (
                    <small>Manual entry</small>
                  )}
                  {i.quote && (
                    <button
                      className="evidence"
                      onClick={() => {
                        Q(i.quote);
                        document
                          .querySelector(".grid")
                          ?.scrollIntoView({ behavior: "smooth" });
                      }}
                    >
                      “{i.quote}”
                    </button>
                  )}
                  {i.question && (
                    <p>
                      {i.question} {i.cost > 0 && " +" + money(p, i.cost)}{" "}
                      {!i.share && "(private)"}
                    </p>
                  )}
                  {p.answers[i.id] && (
                    <div className="answer">
                      Client · {p.answers[i.id].value || p.answers[i.id].action}
                    </div>
                  )}
                </div>
              ))}
          </div>
        </div>
        <aside>
          <div className="panel">
            <h3>Client review</h3>
            <p>
              {Object.keys(p.answers).length} / {cards.length} decisions
              recorded
            </p>
            <button
              className="wide primary"
              onClick={() => copy(promptList(p))}
            >
              <Copy />
              Copy questions
            </button>
            {!p.listed && (
              <button className="wide" onClick={() => O("Share")}>
                <Link2 />
                Share review
              </button>
            )}
          </div>
          {stats(p)}
          <div className="panel">
            <h3>Priority questions</h3>
            {promptList(p)
              .split("\n")
              .slice(0, 5)
              .map((line: string, i: number) => (
                <p key={i}>{line}</p>
              ))}
            <button className="wide" onClick={() => S("Brief")}>
              View brief <ArrowRight />
            </button>
          </div>
        </aside>
      </div>
    );
  }
  function workspace(p: Row) {
    if (p.stage === "Listed")
      return (
        <div className="panel">
          <h1>{p.title}</h1>
          <p>{p.source}</p>Waiting for a developer.{" "}
          <button onClick={() => write("delete")}>Withdraw</button>
        </div>
      );
    return (
      <>
        <div className="flex">
          <h1>{p.title}</h1>
          <span className="badge">{p.stage}</span>
          {owner && !p.listed && (
            <button className="push" onClick={() => O("Share")}>
              <Link2 />
              Share review
            </button>
          )}
          {owner && !p.listed && (
            <button
              aria-label="Delete"
              onClick={() =>
                confirm("Permanently delete project and versions?") &&
                write("delete")
              }
            >
              <Trash2 />
            </button>
          )}
          {p.role === "customer" && !p.history.length && (
            <button
              onClick={() =>
                confirm(
                  "Clear the workspace and relist the original request?",
                ) && write("release")
              }
            >
              Release assignment
            </button>
          )}
        </div>
        <div className="tabs">
          {["Review", "Brief", "Discussion", "Versions"].map((x) => (
            <button
              className={section === x ? "current" : ""}
              key={x}
              onClick={() => S(x)}
            >
              {x}
              {x === "Discussion" && p.messages.length
                ? " " + p.messages.length
                : ""}
            </button>
          ))}
        </div>
        {section === "Discussion" ? (
          chat(p)
        ) : section === "Versions" ? (
          history(p)
        ) : section === "Brief" ? (
          brief(p)
        ) : owner ? (
          review(p)
        ) : (
          <>
            <Deck
              key={p.id}
              p={p}
              cards={cards}
              write={write}
              busy={busy}
              batch={batch}
              setBatch={Z}
              showBrief={() => S("Brief")}
            />
            {stats(p)}
          </>
        )}
      </>
    );
  }
  function dialog() {
    if (["Register", "Sign in"].includes(modal))
      return (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            let f = new FormData(e.currentTarget);
            sign(
              modal === "Register" ? "register" : "login",
              String(f.get("email")),
              String(f.get("password")),
            );
          }}
        >
          <p>
            Register to keep guest drafts. Signing into an existing account
            switches workspaces.
          </p>
          <input name="email" type="email" required placeholder="Email" />
          <input
            type="password"
            name="password"
            minLength={8}
            required
            placeholder="Password · 8+ characters"
          />
          <button className="primary">{modal}</button>
          <button
            type="button"
            onClick={() => O(modal === "Register" ? "Sign in" : "Register")}
          >
            {modal === "Register"
              ? "Already registered? Sign in"
              : "Create account"}
          </button>
        </form>
      );
    if (!d) return null;
    if (modal === "Share")
      return (
        <>
          <p>
            Anyone with the link can respond, see included items, estimates,
            shared notes, versions and discussion. Review the brief first.
            Creating a new link invalidates the old one.
          </p>
          {link && d.expires * 1000 > Date.now() && (
            <>
              <input readOnly value={link} />
              <div style={{ textAlign: "center" }}>
                <QRCodeSVG value={link} size={170} marginSize={3} />
              </div>
              <div className="flex">
                <button className="primary" onClick={() => copy(link)}>
                  Copy link
                </button>
                <a href={link} target="_blank" rel="noreferrer">
                  Open review
                </a>
              </div>
            </>
          )}
          {d.expires > 0 && (
            <p>
              Expiry: {date(d.expires)}{" "}
              <button onClick={() => write("revoke")}>Revoke</button>
            </p>
          )}
          <div className="flex">
            <button onClick={() => write("share", { short: true })}>
              Create 24h link
            </button>
            <button onClick={() => write("share")}>Create 7-day link</button>
          </div>
        </>
      );
    if (modal === "Project settings")
      return (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            let f = Object.fromEntries(new FormData(e.currentTarget));
            save({ ...f, budget: f.budget || null, base: f.base || null });
          }}
        >
          <label>
            Project name
            <input
              name="title"
              required
              maxLength={100}
              defaultValue={d.title}
            />
          </label>
          <label>
            Currency
            <select name="currency" defaultValue={d.currency}>
              {["", "INR", "USD", "EUR", "GBP"].map((c) => (
                <option value={c} key={c}>
                  {c || "Not specified"}
                </option>
              ))}
            </select>
          </label>
          <label>
            Client budget
            <input
              type="number"
              min="0"
              name="budget"
              defaultValue={d.budget ?? ""}
            />
          </label>
          <label>
            Base estimate
            <input
              type="number"
              min="0"
              name="base"
              defaultValue={d.base ?? ""}
            />
          </label>
          <label>
            Shared brief notes
            <textarea name="notes" defaultValue={d.notes} />
          </label>
          <button className="primary">Save settings</button>
        </form>
      );
    const field = (k: string, v: any) =>
      I({ ...item, [k]: v, ...(k === "label" ? { quote: "" } : {}) });
    return (
      <form
        onSubmit={(e) => {
          e.preventDefault();
          let list = d.items.filter((i: Row) => i.id !== item.id);
          save({ items: [...list, item] });
        }}
      >
        <label>
          Requirement
          <input
            required
            value={item.label}
            onChange={(e) => field("label", e.target.value)}
          />
        </label>
        <label>
          Classification
          <select
            value={item.status}
            onChange={(e) =>
              I({
                ...item,
                status: e.target.value,
                share: true,
                question: ["Confirmed", "Excluded"].includes(e.target.value)
                  ? ""
                  : item.question,
              })
            }
          >
            {statuses.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
        {item.quote && <small>Original evidence · {item.quote}</small>}
        <label>
          Client question
          <input
            value={item.question}
            placeholder="Leave blank for a settled item"
            onChange={(e) => field("question", e.target.value)}
          />
        </label>
        {item.question && (
          <>
            <label>
              Answer type
              <select
                value={item.kind}
                onChange={(e) => field("kind", e.target.value)}
              >
                {["yes", "text", "date", "amount", "choice", "multi"].map(
                  (s) => (
                    <option value={s} key={s}>
                      {s === "yes" ? "Yes or no" : s}
                    </option>
                  ),
                )}
              </select>
            </label>
            {["choice", "multi"].includes(item.kind) && (
              <label>
                Choices, separated by commas
                <input
                  required
                  value={item.options.join(",")}
                  onChange={(e) => field("options", e.target.value.split(","))}
                />
              </label>
            )}
            <div className="flex">
              {["cost", "days", "priority"].map((k, n) => (
                <label key={k} style={{ flex: 1 }}>
                  {["Added cost", "Effort days", "Priority 1–5"][n]}
                  <input
                    type="number"
                    min={n === 2 ? 1 : 0}
                    max={n === 2 ? 5 : undefined}
                    value={item[k] || ""}
                    onChange={(e) => field(k, +e.target.value)}
                  />
                </label>
              ))}
            </div>
            <label>
              Ask only after yes to
              <select
                value={item.depends || ""}
                onChange={(e) => field("depends", e.target.value)}
              >
                <option value="">Always ask</option>
                {d.items
                  .filter(
                    (i: Row) =>
                      i.id !== item.id &&
                      !i.depends &&
                      i.kind === "yes" &&
                      i.question,
                  )
                  .map((i: Row) => (
                    <option key={i.id} value={i.id}>
                      {i.label}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              <input
                type="checkbox"
                checked={item.share}
                onChange={(e) => field("share", e.target.checked)}
              />{" "}
              Show in client review
            </label>
            <label>
              <input
                type="checkbox"
                checked={!!item.required}
                onChange={(e) => field("required", e.target.checked)}
              />{" "}
              Required feature
            </label>
          </>
        )}
        <label>
          <input
            type="checkbox"
            checked={!!item.done}
            onChange={(e) => field("done", e.target.checked)}
          />{" "}
          Completed deliverable
        </label>
        <small>
          Changes reset approval and this item’s answer. Resolve private
          questions before approval.
        </small>
        <div className="flex">
          <button className="primary">Save item</button>
          <button
            type="button"
            onClick={() =>
              confirm("Remove this item and its follow-up questions?") &&
              save({
                items: d.items.filter(
                  (i: Row) => i.id !== item.id && i.depends !== item.id,
                ),
              })
            }
          >
            Remove with follow-ups
          </button>
        </div>
      </form>
    );
  }
  return (
    <>
      <header>
        <Brand />
        {route !== "review" && (
          <>
            <nav className={menu ? "open" : ""}>
              <button onClick={home}>
                <Plus />
                New brief
              </button>
              <button onClick={() => open("projects")}>
                <Layers />
                Projects
              </button>
              <button onClick={() => open("market")}>
                <Globe />
                Marketplace
              </button>
            </nav>
            {me.email ? (
              <button
                className="push"
                onClick={() => confirm("Sign out?") && sign("logout")}
              >
                Sign out
              </button>
            ) : (
              <button className="push" onClick={() => O("Sign in")}>
                Sign in
              </button>
            )}
            <button
              aria-label="Menu"
              className="mobile"
              onClick={() => G(!menu)}
            >
              <PanelLeft />
            </button>
          </>
        )}
      </header>
      <main className={side || !d ? "narrow" : ""}>
        {error ? (
          <div className="panel">
            {error} <a href="#">Go home</a>
          </div>
        ) : d ? (
          workspace(d)
        ) : route === "projects" ? (
          <>
            <h1>Your projects</h1>
            <p>
              {me.email ||
                "Guest workspace · Register to keep access across devices."}
            </p>
            {projectList(me.projects)}
            <button className="primary" onClick={home}>
              New brief
            </button>
          </>
        ) : route === "market" ? (
          board
        ) : route ? (
          <p>Loading workspace…</p>
        ) : (
          dashboard
        )}
      </main>
      {modal && (
        <div
          className="overlay"
          onClick={(e) => e.target === e.currentTarget && O("")}
        >
          <div className="dialog panel" role="dialog" aria-modal="true">
            <div className="flex">
              <h2>{modal}</h2>
              <button aria-label="Close" className="push" onClick={() => O("")}>
                <X />
              </button>
            </div>
            {dialog()}
          </div>
        </div>
      )}
      {toast && (
        <div role="status" className="toast">
          {toast}
        </div>
      )}
    </>
  );
}
function Deck({ p, cards, write, busy, batch, setBatch, showBrief }: any) {
  const [focus, select] = state(""),
    [stack, update] = state<string[]>([]),
    [val, V] = state(""),
    [summary, Y] = state(false);
  const current = cards.slice(batch * 10, batch * 10 + 10),
    i =
      current.find((c: Row) => c.id === focus) ||
      current.find((c: Row) => !p.answers[c.id]);
  const start = ref([0, 0]);
  async function decide(action: string) {
    if (!i || busy) return;
    if (await write("answer", { id: i.id, action, value: val })) {
      update([...stack, i.id]);
      select("");
      V("");
    }
  }
  async function undo() {
    const id = stack.at(-1);
    if (id && (await write("answer", { id, action: "Undo" }))) {
      update(stack.slice(0, -1));
      select(id);
      Y(false);
      V("");
    }
  }
  const over =
    i &&
    p.base != null &&
    p.budget != null &&
    p.summary.total +
      (p.answers[i.id]?.action === "Yes" ? 0 : i.cost) -
      p.budget;
  const closed = p.stage === "Approved";
  return (
    <div className="panel">
      <div className="flex">
        <small>
          Review {batch + 1} ·{" "}
          {current.filter((c: Row) => p.answers[c.id]).length} /{" "}
          {current.length} answered
        </small>
        {!closed && stack.length > 0 && (
          <button disabled={busy} onClick={undo}>
            <Undo />
            Undo
          </button>
        )}
        <button className="push" onClick={() => Y(!summary)}>
          {summary ? "Resume" : "Summary"}
        </button>
      </div>
      {!closed && i && !summary ? (
        <div
          className="swipe"
          key={i.id}
          onTouchStart={(e) => {
            start.current = [e.touches[0].clientX, e.touches[0].clientY];
          }}
          onTouchEnd={(e) => {
            let dx = e.changedTouches[0].clientX - start.current[0],
              dy = e.changedTouches[0].clientY - start.current[1];
            if (
              i.kind === "yes" &&
              Math.abs(dx) > 80 &&
              Math.abs(dx) > Math.abs(dy) * 1.7
            )
              decide(dx > 0 ? "Yes" : "No");
          }}
        >
          <span className="badge">{i.category}</span>
          <h2>{i.question}</h2>
          {i.kind === "yes" ? (
            <p>Swipe right to include or left to exclude.</p>
          ) : i.kind === "choice" || i.kind === "multi" ? (
            i.options.map((o: string) => (
              <button
                key={o}
                className={val.split(", ").includes(o) ? "chosen" : ""}
                onClick={() => {
                  let a = val ? val.split(", ") : [];
                  V(
                    i.kind === "choice"
                      ? o
                      : a.includes(o)
                        ? a.filter((x) => x !== o).join(", ")
                        : [...a, o].join(", "),
                  );
                }}
              >
                {o}
              </button>
            ))
          ) : (
            <input
              type={i.kind === "amount" ? "number" : i.kind}
              placeholder="Type your answer"
              value={val}
              onChange={(e) => V(e.target.value)}
            />
          )}
          {(i.cost > 0 || i.days > 0) && (
            <p>
              +{money(p, i.cost)} · {i.days} extra effort days
            </p>
          )}
          {over > 0 && (
            <div className="warn">
              Over budget by {money(p, over)} if included
            </div>
          )}
          <div className="flex actions">
            {i.kind === "yes" && (
              <button disabled={busy} onClick={() => decide("No")}>
                <X />
                No
              </button>
            )}
            <button
              className="primary"
              disabled={busy || (i.kind !== "yes" && !val.trim())}
              onClick={() => decide("Yes")}
            >
              <Check />
              {i.kind === "yes" ? "Yes" : "Save answer"}
            </button>
          </div>
          <button disabled={busy} onClick={() => decide("Discuss")}>
            Discuss
          </button>{" "}
          <button disabled={busy} onClick={() => decide("Later")}>
            Later
          </button>
        </div>
      ) : (
        <>
          <h2>Review your answers</h2>
          {cards.map((c: Row, n: number) => (
            <div className="project" key={c.id}>
              <span>{c.question}</span>
              <button
                className="push"
                disabled={closed}
                onClick={() => {
                  select(c.id);
                  setBatch(Math.floor(n / 10));
                  V(p.answers[c.id]?.value || "");
                  Y(false);
                }}
              >
                {p.answers[c.id]?.value || p.answers[c.id]?.action || "Answer"}
              </button>
            </div>
          ))}
          {cards.length > (batch + 1) * 10 && (
            <button
              onClick={() => {
                setBatch(batch + 1);
                Y(false);
              }}
            >
              Next review
            </button>
          )}
          {!closed && !p.submitted && (
            <button
              className="primary"
              disabled={busy}
              onClick={async () => {
                if (await write("submit")) showBrief();
              }}
            >
              Submit responses
            </button>
          )}{" "}
          <button onClick={showBrief}>View brief</button>
        </>
      )}
    </div>
  );
}
