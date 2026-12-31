import { useState } from "react";
import {
  AlertCircle,
  Ban,
  CheckCircle2,
  ChevronLeft,
  FileText,
  HelpCircle,
  Lightbulb,
  ListChecks,
  Pencil,
  Plus,
  Quote,
  Undo2,
} from "lucide-react";
import { CopyButton, Modal } from "../components/Common";
import {
  Props,
  Card,
  Item,
  Project,
  Draft,
  uid,
  money,
  date,
  questions,
} from "../lib/api";

const icons = {
  Confirmed: CheckCircle2,
  Unclear: HelpCircle,
  Missing: AlertCircle,
  Suggested: Lightbulb,
  Excluded: Ban,
};
export function DecisionField({
  card,
  value,
  currency,
  label = "Decision",
}: {
  card: Card;
  value?: string;
  currency: string;
  label?: string;
}) {
  const previous = value === "Deferred" || value === "Discuss" ? "" : value;
  if (card.kind === "radio" || card.kind === "checkbox") {
    return (
      <fieldset>
        <legend>{label}</legend>
        {card.options.map((option) => (
          <label className="inline" key={option}>
            <input
              type={card.kind}
              name="value"
              value={option}
              required={card.kind === "radio"}
              defaultChecked={previous?.split(" | ").includes(option)}
            />
            {option}
          </label>
        ))}
      </fieldset>
    );
  }
  const amount = card.kind === "amount";
  return (
    <label>
      {label}
      {amount ? " (" + currency + ")" : ""}
      <input
        required
        name="value"
        type={amount ? "number" : card.kind}
        min={amount ? 0 : undefined}
        step={amount ? "0.01" : undefined}
        maxLength={2000}
        defaultValue={previous}
      />
    </label>
  );
}
export function Budget({ p }: { p: Project }) {
  const { draft: d, state: s } = p;
  return (
    <section className="budget">
      <div className="row">
        <small>Stated budget</small>
        <b>{d.budget === null ? "To be confirmed" : money(d, d.budget)}</b>
      </div>
      <small>
        {s.unknown.length
          ? "Partial estimate · excludes unpriced extras"
          : "Provisional estimate"}
      </small>
      <div className="price">{money(d, s.total)}</div>
      {s.days > 0 && <p>+{s.days} person-days of effort</p>}
      {s.over > 0 && (
        <p className="amber">
          {money(d, s.over)} above the stated budget. No additional spending
          approved.
        </p>
      )}
      {s.unknown.map((x) => (
        <p key={x}>Unpriced extra · {x}</p>
      ))}
      {s.conflicts.map((x) => (
        <p key={x} className="error">
          <AlertCircle />
          {x}
        </p>
      ))}
    </section>
  );
}
export function Editor({ p, write, busy }: Props) {
  const { draft: d, state: s } = p;
  const [tab, show] = useState("Brief"),
    [selected, pick] = useState(""),
    [edit, change] = useState<Item>(),
    [filter, set] = useState("All"),
    [prev, undo] = useState<{ draft: Draft; rev: number }>(),
    [meta, open] = useState(false);
  const index = d.items.findIndex((i) => i.id === selected),
    ev = d.items[index]?.evidence;
  async function save(delta: Partial<Draft>) {
    const result = await write("requirements", { draft: { ...d, ...delta } });
    if (result) {
      undo({ draft: d, rev: result.rev });
      change(undefined);
      open(false);
    }
  }
  function focus(id: string) {
    requestAnimationFrame(() => document.getElementById(id)?.focus());
  }
  const qs = (
    <>
      <div className="row">
        <h2>Decisions</h2>
        <button className="closeQ" onClick={() => show("Brief")}>
          Back
        </button>
      </div>
      <small>
        {s.active.length
          ? s.active.length -
            s.pending.length +
            " of " +
            s.active.length +
            " decisions resolved"
          : "Review needed"}
      </small>
      {d.cards
        .filter((c) => s.pending.includes(c.id))
        .slice(0, 1)
        .map((c) => (
          <div className="first" key={c.id}>
            <strong>{c.question}</strong>
            <p>{c.reason}</p>
          </div>
        ))}
      <CopyButton label="Copy questions" value={questions(p)} />
      <Budget p={p} />
      {d.cards
        .filter((c) => s.active.includes(c.id))
        .map((c) => (
          <details key={c.id}>
            <summary>
              {!s.pending.includes(c.id) && <CheckCircle2 />}
              {c.question}
            </summary>
            <p>{c.reason}</p>
            <form
              key={d.answers[c.id] || ""}
              onSubmit={(e) => {
                e.preventDefault();
                save({
                  answers: {
                    ...d.answers,
                    [c.id]: new FormData(e.currentTarget)
                      .getAll("value")
                      .join(" | "),
                  },
                });
              }}
            >
              {c.kind === "binary" ? (
                <label>
                  Decision
                  <select name="value" defaultValue={d.answers[c.id]}>
                    <option>Deferred</option>
                    <option>Include</option>
                    <option>Exclude</option>
                    <option>Discuss</option>
                  </select>
                </label>
              ) : (
                <DecisionField
                  card={c}
                  value={d.answers[c.id]}
                  currency={d.currency}
                />
              )}
              <button className="border" disabled={busy}>
                Record answer
              </button>
            </form>
          </details>
        ))}
    </>
  );
  return (
    <>
      <div className="paneTabs">
        {["Source", "Brief", "Questions"].map((t) => (
          <button key={t} aria-pressed={tab === t} onClick={() => show(t)}>
            {t}
          </button>
        ))}
      </div>
      <div className={"editor pane" + tab}>
        <aside className="source" aria-label="Request sources">
          <h2>
            <Quote /> Source
          </h2>
          {d.sources.map((src, k) => {
            const chars = Array.from(src.text),
              active = ev?.message === src.id;
            return (
              <section key={src.id}>
                <small>
                  {k ? "Clarification" : "Original request"} · {date(src.date)}
                </small>
                <div className="quote">
                  {active && ev ? (
                    <>
                      {chars.slice(0, ev.start).join("")}
                      <mark id="quote" tabIndex={-1}>
                        {ev.quote}
                      </mark>
                      <span className="marker">{index + 1}</span>
                      {chars.slice(ev.end).join("")}
                    </>
                  ) : (
                    src.text
                  )}
                </div>
                {active && (
                  <button
                    className="link"
                    onClick={() => {
                      show("Brief");
                      focus(selected);
                    }}
                  >
                    <ChevronLeft />
                    Back to requirement
                  </button>
                )}
              </section>
            );
          })}
          <p className="badge amber">
            <AlertCircle />
            {d.mode}
          </p>
          {d.warnings.map((w, k) => (
            <p key={k}>{w}</p>
          ))}
          <p>
            Check each point against the original. Confirmed means explicitly
            stated. Joint approval is separate.
          </p>
        </aside>
        <section className="paper draft">
          <div className="row">
            <h2>
              <FileText /> Working brief
            </h2>
            <div>
              <button
                disabled={!prev || prev.rev !== p.rev || busy}
                aria-label="Undo edit"
                onClick={async () => {
                  if (
                    prev &&
                    prev.rev === p.rev &&
                    (await write("edit", { draft: prev.draft }))
                  )
                    undo(undefined);
                }}
              >
                <Undo2 />
              </button>
              <button onClick={() => open(true)}>
                <Pencil />
                Edit details
              </button>
            </div>
          </div>
          <p>
            {d.overview ||
              "Add an overview, timeline and acceptance criteria in Edit details."}
          </p>
          <div className="inline filters">
            {["All", ...Object.keys(icons)].map((k) => (
              <button
                key={k}
                aria-pressed={filter === k}
                onClick={() => set(k)}
              >
                {k}
              </button>
            ))}
          </div>
          {[
            "Deliverables",
            "Exclusions",
            "Responsibilities",
            "Budget",
            "Dates",
            "Acceptance criteria",
            "Context",
          ].map((section) => {
            const rows = d.items.filter(
              (i) =>
                (i.classification === "Excluded" ? "Exclusions" : i.section) ===
                  section &&
                (filter === "All" || i.classification === filter),
            );
            return rows.length ? (
              <section key={section}>
                <h3>{section}</h3>
                {rows.map((i) => {
                  const Icon = icons[i.classification];
                  return (
                    <div
                      key={i.id}
                      className={"claim " + (i.id === selected ? "chosen" : "")}
                    >
                      {i.classification === "Confirmed" &&
                        i.section === "Deliverables" && (
                          <input
                            aria-label={"Complete " + i.title}
                            type="checkbox"
                            checked={i.done}
                            onChange={() =>
                              save({
                                items: d.items.map((j) =>
                                  j === i ? { ...i, done: !i.done } : j,
                                ),
                              })
                            }
                          />
                        )}
                      <div>
                        <button
                          id={i.id}
                          className="claimText"
                          onClick={() => {
                            if (!i.evidence) {
                              change(i);
                              return;
                            }
                            pick(i.id);
                            show("Source");
                            focus("quote");
                          }}
                        >
                          {i.evidence && (
                            <span className="marker">
                              {d.items.indexOf(i) + 1}
                            </span>
                          )}
                          {i.title}
                        </button>
                        {i.detail && <p>{i.detail}</p>}
                        <div className="inline">
                          <span className={"badge " + i.classification}>
                            <Icon />
                            {i.classification}
                          </span>
                          <small>
                            {i.verification} · {i.origin}
                          </small>
                        </div>
                      </div>
                      <button
                        aria-label={"Edit " + i.title}
                        onClick={() => change(i)}
                      >
                        <Pencil />
                      </button>
                    </div>
                  );
                })}
              </section>
            ) : null;
          })}
          <button
            className="link"
            onClick={() =>
              change({
                title: "",
                detail: "",
                section: "Deliverables",
                id: uid(),
                done: false,
                classification: "Suggested",
                origin: "Developer entry",
                verification: "Human verified",
                previous: [],
                evidence: null,
              })
            }
          >
            <Plus />
            Add requirement
          </button>
          {d.cards
            .filter((c) => d.answers[c.id])
            .map((c) => (
              <p key={c.id}>
                {c.question} <b>{d.answers[c.id]}</b>
              </p>
            ))}
        </section>
        <aside className="decisions" aria-label="Project decisions">
          {qs}
        </aside>
      </div>
      {tab === "Questions" && (
        <div className="midModal">
          <Modal title="Questions" close={() => show("Brief")}>
            {qs}
          </Modal>
        </div>
      )}
      {meta && (
        <Modal title="Edit project details" close={() => open(false)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              save(Object.fromEntries(new FormData(e.currentTarget)));
            }}
          >
            {(
              ["title", "client", "overview", "timeline", "acceptance"] as const
            ).map((k) => (
              <label key={k}>
                {k === "acceptance"
                  ? "Acceptance criteria"
                  : k[0].toUpperCase() + k.slice(1)}
                {["title", "client"].includes(k) ? (
                  <input
                    required={k === "title"}
                    name={k}
                    maxLength={200}
                    defaultValue={d[k]}
                  />
                ) : (
                  <textarea name={k} defaultValue={d[k]} />
                )}
              </label>
            ))}
            <button className="primary" disabled={busy}>
              Save details
            </button>
          </form>
        </Modal>
      )}
      {edit && (
        <Modal title="Edit requirement" close={() => change(undefined)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const item = {
                ...edit,
                ...Object.fromEntries(new FormData(e.currentTarget)),
              } as Item;
              save({
                items: d.items.some((i) => i.id === edit.id)
                  ? d.items.map((i) => (i.id === edit.id ? item : i))
                  : [...d.items, item],
              });
            }}
          >
            <label>
              Title
              <input
                autoFocus
                required
                maxLength={500}
                name="title"
                defaultValue={edit.title}
              />
            </label>
            <label>
              Description
              <textarea name="detail" defaultValue={edit.detail} />
            </label>
            <label>
              Classification
              <select name="classification" defaultValue={edit.classification}>
                {Object.keys(icons).map((k) => (
                  <option key={k}>{k}</option>
                ))}
              </select>
            </label>
            <label>
              Section
              <select name="section" defaultValue={edit.section}>
                {[
                  "Deliverables",
                  "Context",
                  "Budget",
                  "Responsibilities",
                  "Dates",
                  "Acceptance criteria",
                ].map((k) => (
                  <option key={k}>{k}</option>
                ))}
              </select>
            </label>
            {[...edit.previous, edit.evidence].map(
              (x, k) => x && <p key={k}>Source · {x.quote}</p>,
            )}
            <button disabled={busy} className="primary">
              Save requirement
            </button>
          </form>
        </Modal>
      )}
    </>
  );
}
