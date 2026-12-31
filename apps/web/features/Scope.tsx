import { useState } from "react";
import { Download, Printer, CheckCircle2 } from "lucide-react";
import { Props, Project, checklist, questions, date } from "../lib/api";
import { CopyButton } from "../components/Common";
import { Budget } from "./Editor";
type Participant = Props & { client?: boolean; anchor?: string };

export function Discussion({ p, write, busy, client, anchor }: Participant) {
  const [kind, set] = useState("message");
  const choices = [
    ...p.draft.items.map((i) => [i.id, i.title]),
    ...p.draft.cards.map((c) => [c.id, c.question]),
  ];
  return (
    <section className="paper document">
      <div className="row">
        <h2>Discussion</h2>
        {!client && (
          <CopyButton value={questions(p, 500)} label="Copy agenda" />
        )}
      </div>
      {!client && (
        <p>
          {p.review
            ? "New messages are visible to this review link."
            : "Start a review to share new messages. Existing notes stay here."}
        </p>
      )}
      {p.threads.map((t) => (
        <div key={t.id} className="questionRow" data-author={t.actor}>
          <small>
            {t.actor} · {date(t.date)} · {t.kind}
          </small>
          <h3>{choices.find((x) => x[0] === t.anchor)?.[1]}</h3>
          <p>{t.text}</p>
          {t.kind === "outcome" &&
            (t.confirmed.length === 2 ? (
              <span className="badge success">Outcome confirmed</span>
            ) : client ? (
              <button onClick={() => write("acceptOutcome", { id: t.id })}>
                Confirm outcome
              </button>
            ) : (
              <small>Awaiting client acknowledgement</small>
            ))}
        </div>
      ))}
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          const form = e.currentTarget,
            f = new FormData(form);
          if (
            await write(kind, {
              id: String(f.get("anchor")),
              value: [f.get("time"), f.get("zone"), f.get("text")]
                .filter(Boolean)
                .join(" · "),
            })
          )
            form.reset();
        }}
      >
        <label>
          Regarding
          <select name="anchor" defaultValue={anchor}>
            <option value="">General terms</option>
            {choices.map(([id, v]) => (
              <option key={id} value={id}>
                {v}
              </option>
            ))}
          </select>
        </label>
        {!client && (
          <label>
            Type
            <select value={kind} onChange={(e) => set(e.target.value)}>
              <option value="message">Message</option>
              <option value="meetings">Propose a time</option>
              <option value="outcome">Record meeting outcome</option>
            </select>
          </label>
        )}
        {kind === "meetings" && (
          <>
            <label>
              Meeting time
              <input type="datetime-local" required name="time" />
            </label>
            <label>
              Time zone
              <input
                name="zone"
                required
                defaultValue={Intl.DateTimeFormat().resolvedOptions().timeZone}
              />
            </label>
          </>
        )}
        <label>
          Message
          <textarea name="text" required />
        </label>
        <button disabled={busy} className="primary">
          Post to discussion
        </button>
      </form>
    </section>
  );
}
export function terms(rows: Project["rows"]) {
  return Object.entries(rows)
    .map(([k, v]) => (/^[0-9a-f-]{32,36}$/.test(k) ? "" : k + " · ") + v)
    .join("\n\n");
}
export function Versions({ p, write, busy, client }: Participant) {
  return (
    <>
      {p.versions
        .slice()
        .reverse()
        .map((v) => (
          <article className="paper version" key={v.number}>
            <h2>
              {v.title} · Version {v.number}
            </h2>
            <p>
              {v.status} · {date(v.date)}
            </p>
            <details>
              <summary>Compare changes</summary>
              {Object.entries(v.diff).map(([k, rows]) => (
                <section key={k}>
                  <h3>
                    {k} ({rows.length})
                  </h3>
                  {rows.map((r, n) => (
                    <p key={n}>{r}</p>
                  ))}
                </section>
              ))}
            </details>
            <details>
              <summary>Full proposed brief</summary>
              <div className="text">{terms(v.rows)}</div>
            </details>
            {Object.entries(v.approvals).map(([actor, t]) => (
              <p key={actor}>
                <CheckCircle2 /> {actor} acknowledged version {v.number} ·{" "}
                {date(t)}
              </p>
            ))}
            {v.status === "Awaiting approvals" && (
              <>
                <p>
                  This acknowledges this scope version. A private link does not
                  verify identity.
                </p>
                {!v.approvals[client ? "Client link" : "Developer"] && (
                  <button
                    className="primary"
                    disabled={busy}
                    onClick={() => write("confirm", { version: v.number })}
                  >
                    Confirm version {v.number}
                  </button>
                )}
                {client && (
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      write("request", {
                        value: String(
                          new FormData(e.currentTarget).get("message"),
                        ),
                        version: v.number,
                      });
                    }}
                  >
                    <label>
                      Requested changes
                      <textarea name="message" required />
                    </label>
                    <button>Request changes</button>
                  </form>
                )}
              </>
            )}
          </article>
        ))}
    </>
  );
}
export function Document({ p, write, busy }: Props) {
  const d = p.draft,
    heading =
      p.status && p.status !== "Draft"
        ? "Version " + p.versions.at(-1)?.number + " · " + p.status
        : "Working draft · Revision " + p.rev,
    body = [
      "# " + d.title,
      heading,
      "## Checklist",
      checklist(d),
      "## Terms",
      terms(p.rows),
      ...p.state.conflicts.map((x) => "Conflict · " + x),
      "## Open decisions",
      questions(p, 500) || "None recorded",
    ].join("\n\n");
  return (
    <div className="split brief">
      <article className="paper">
        <small>{heading}</small>
        <h1>{d.title}</h1>
        <h2>Checklist</h2>
        <div className="text">
          {checklist(d) || "No confirmed deliverables yet."}
        </div>
        <h2>Terms</h2>
        <div className="text">{terms(p.rows)}</div>
        <Budget p={p} />
        <h2>Open decisions</h2>
        <div className="text">{questions(p, 500) || "None recorded"}</div>
      </article>
      <aside>
        <CopyButton label="Copy brief" value={body} />
        <CopyButton label="Copy checklist" value={checklist(d)} />
        <CopyButton label="Copy questions" value={questions(p)} />
        <a
          className="btn"
          download="brief.md"
          href={"data:text/markdown;charset=utf-8," + encodeURIComponent(body)}
        >
          <Download />
          Markdown
        </a>
        <button onClick={() => window.print()}>
          <Printer />
          Print / PDF
        </button>
        {p.id && p.role !== "viewer" && (
          <>
            <p>
              Sending a version shares the terms shown here with your current
              review link. Check for sensitive details.
            </p>
            <button
              className="primary"
              disabled={busy}
              onClick={() => write("versions")}
            >
              Send version for approval
            </button>
            <Versions p={p} write={write} busy={busy} />
          </>
        )}
      </aside>
    </div>
  );
}
export function History(props: Props) {
  const { p, write, busy } = props;
  return (
    <div className="split historyLayout">
      <section>
        <h1>Version history</h1>
        <Versions {...props} />
        {!p.versions.length && (
          <p>Send a version from Brief after resolving the decisions.</p>
        )}
        {p.versions.some((v) => v.status === "Confirmed") && (
          <form
            className="paper"
            onSubmit={(e) => {
              e.preventDefault();
              write("changes", {
                value: String(new FormData(e.currentTarget).get("message")),
              });
            }}
          >
            <label>
              Later client message
              <textarea name="message" required />
            </label>
            <button className="primary">Compare changes</button>
          </form>
        )}
        {p.changes.map((c) => (
          <article className="paper" key={c.id}>
            <h2>
              {c.kind} · Version {c.baseline}
            </h2>
            <p>Earlier · {c.prior || "No match"}</p>
            <p>Proposed · {c.text}</p>
            {c.merged ? (
              <small>Added to working draft</small>
            ) : (
              <button
                disabled={busy}
                onClick={() => write("merge", { id: c.id })}
              >
                Add as proposal
              </button>
            )}
          </article>
        ))}
      </section>
      <aside>
        <h2>Activity</h2>
        {p.history
          .slice()
          .reverse()
          .map((h) => (
            <div key={h.rev} className="questionRow">
              <small>
                {date(h.date)} · {h.actor}
              </small>
              <p>
                {h.action} {h.version ? "version " + h.version : ""}{" "}
                {h.question} {h.value}
              </p>
              <small>
                Estimate ·{" "}
                {h.estimate == null
                  ? "Unpriced"
                  : h.currency + " " + h.estimate / 100}
              </small>
            </div>
          ))}
      </aside>
    </div>
  );
}
