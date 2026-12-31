import { useState, useEffect } from "react";
import { QRCodeSVG } from "qrcode.react";
import { motion, useReducedMotion } from "motion/react";
import {
  ArrowUp,
  ArrowDown,
  Check,
  Clock,
  GripHorizontal,
  MessageCircle,
  Pencil,
  Plus,
  Undo2,
  X,
} from "lucide-react";
import { api, Card, Props, Project, uid, money } from "../lib/api";
import { CopyButton, Modal } from "../components/Common";
import { Budget } from "./Editor";
import { Discussion, Versions } from "./Scope";

const minor = (v: FormDataEntryValue | null) =>
  v ? Math.round(Number(v) * 100) : null;
const blank = (): Card => ({
  id: uid(),
  question: "",
  group: "Scope",
  kind: "binary",
  reason: "",
  included: false,
  parent: "",
  relation: "Follow-up",
  item: "",
  options: [],
  days: 0,
  price: null,
});
export function Builder({ p, write, busy }: Props) {
  const { draft: d, review: r } = p;
  const [ids, pick] = useState<string[]>([]),
    [editing, edit] = useState<Card>(),
    [link, share] = useState(""),
    [days, set] = useState(7),
    [preview, show] = useState<Project>(),
    [error, fail] = useState("");
  useEffect(() => {
    let cancelled = false;
    async function load() {
      if (!ids.length) {
        show(undefined);
        fail("");
        return;
      }
      try {
        const v = await api<Project>("/projects/" + p.id + "/preview", {
          ids,
          key: uid(),
          rev: p.rev,
        });
        if (!cancelled) {
          show(v);
          fail("");
        }
      } catch (e) {
        if (!cancelled) {
          show(undefined);
          fail((e as Error).message);
        }
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [p.id, p.rev, ids]);
  async function save(cards: Card[]) {
    if (await write("requirements", { draft: { ...d, cards } }))
      edit(undefined);
  }
  function move(n: number, to: number) {
    const cards = d.cards.slice();
    cards.splice(to, 0, ...cards.splice(n, 1));
    save(cards);
  }
  return (
    <div className="split">
      <section className="paper">
        <h2>Prepare review</h2>
        <Budget p={p} />
        <form
          key={[d.budget, d.base, d.agreed, d.currency].join()}
          onSubmit={(e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            write("estimates", {
              draft: {
                ...d,
                base: minor(f.get("base")),
                budget: minor(f.get("budget")),
                agreed: minor(f.get("agreed")),
                currency: String(
                  f.get("currency") || d.currency,
                ) as typeof d.currency,
              },
            });
          }}
        >
          <div className="grid2">
            <label>
              Currency
              <select
                name="currency"
                disabled={d.cards.some((c) => c.price !== null)}
                defaultValue={d.currency}
              >
                {["INR", "USD", "GBP", "EUR"].map((k) => (
                  <option key={k}>{k}</option>
                ))}
              </select>
            </label>
            {(["budget", "base", "agreed"] as const).map((k) => (
              <label key={k}>
                {k === "budget"
                  ? "Stated budget"
                  : k === "base"
                    ? "Base estimate"
                    : "Amount for agreement"}
                <input
                  name={k}
                  type="number"
                  min="0"
                  step="0.01"
                  defaultValue={d[k] === null ? "" : d[k] / 100}
                />
              </label>
            ))}
          </div>
          <small>
            Enter all amounts in the same currency. Clear priced extras before
            switching. Changing live terms requires a fresh review.
          </small>
          <button className="border">Save estimate</button>
        </form>
        {r && (
          <div className="first">
            <h3>
              {r.stale ||
                (r.submitted ? "Review submitted" : "Review in progress")}
            </h3>
            <small>Expires {new Date(r.expires * 1000).toLocaleString()}</small>
            {r.ids.map((k) => (
              <p key={k}>
                {d.cards.find((c) => c.id === k)?.question}{" "}
                <strong>{d.answers[k] || "Pending"}</strong>
              </p>
            ))}
            <button
              onClick={async () => {
                if (await write("revoke")) share("");
              }}
            >
              Revoke link
            </button>
          </div>
        )}
        <div className="row">
          <h2>Questions</h2>
          <button className="link" onClick={() => edit(blank())}>
            <Plus />
            Add question
          </button>
        </div>
        <p>
          {ids.length} selected · {d.cards.length - ids.length} outside this
          review. Select up to 10, including prerequisites.
        </p>
        {d.cards.map((c, n) => (
          <div className="questionRow" key={c.id}>
            <label className="inline">
              <input
                type="checkbox"
                disabled={ids.length >= 10 && !ids.includes(c.id)}
                checked={ids.includes(c.id)}
                onChange={(e) =>
                  pick(
                    e.target.checked
                      ? [...ids, c.id]
                      : ids.filter((k) => k !== c.id),
                  )
                }
              />
              {c.question}
            </label>
            <small>
              {c.group} · {c.kind}{" "}
              {c.kind === "binary" &&
                (c.included ? "· In base" : "· " + money(d, c.price))}{" "}
              · {d.answers[c.id] || "Pending"}
            </small>
            <div className="inline">
              <button
                aria-label={"Move up " + c.question}
                disabled={!n}
                onClick={() => move(n, n - 1)}
              >
                <ArrowUp />
              </button>
              <button
                aria-label={"Move down " + c.question}
                disabled={n === d.cards.length - 1}
                onClick={() => move(n, n + 1)}
              >
                <ArrowDown />
              </button>
              <button aria-label={"Edit " + c.question} onClick={() => edit(c)}>
                <Pencil />
              </button>
            </div>
          </div>
        ))}
      </section>
      <aside>
        <h2>Client preview</h2>
        <p>
          Only selected questions, project title, prices and budget are shared
          now. Preview answers stay here.
        </p>
        {error && <p role="alert">{error}</p>}
        {preview && (
          <Portal
            key={ids.join()}
            p={preview}
            busy={busy}
            preview
            write={async (op, a) => {
              try {
                const answers = { ...preview.draft.answers };
                if (op === "undo") delete answers[Object.keys(answers).at(-1)!];
                else if (a?.id) answers[a.id] = a.value || "";
                const v = await api<Project>("/projects/" + p.id + "/preview", {
                  ids,
                  key: uid(),
                  rev: p.rev,
                  draft: { ...preview.draft, answers },
                });
                show({ ...v, undo: !!Object.keys(v.draft.answers).length });
                return v;
              } catch (e) {
                fail((e as Error).message);
              }
            }}
          />
        )}
        <label>
          Expiry in days
          <input
            type="number"
            min="1"
            max="90"
            value={days}
            onChange={(e) => set(+e.target.value)}
          />
        </label>
        <button
          disabled={
            !!error || !preview || busy || !ids.length || days < 1 || days > 90
          }
          className="primary wide"
          onClick={async () => {
            if (
              r &&
              !confirm(
                "Replace the current invitation and reset selected answers?",
              )
            )
              return;
            const v = await write("reviews", { ids, days });
            if (v?.token) share(location.origin + "/review#" + v.token);
          }}
        >
          Create private link
        </button>
        {link && (
          <div className="paper">
            <QRCodeSVG value={link} size={160} title="Review QR code" />
            <input
              aria-label="Private link"
              readOnly
              value={link}
              onFocus={(e) => e.target.select()}
            />
            <CopyButton
              label="Copy invitation"
              value={"Please review these project decisions: " + link}
            />
            <p>
              Anyone with this link can respond and acknowledge a version. Save
              it now. Only its digest is stored.
            </p>
          </div>
        )}
      </aside>
      {editing && (
        <Modal title="Question details" close={() => edit(undefined)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              const c = {
                ...editing,
                ...Object.fromEntries(f),
                options: String(f.get("options") || "")
                  .split(",")
                  .map((x) => x.trim())
                  .filter(Boolean),
                included: f.has("included"),
                days: Number(f.get("days")),
                price: minor(f.get("price")),
              } as Card;
              save(
                d.cards.some((x) => x.id === c.id)
                  ? d.cards.map((x) => (x.id === c.id ? c : x))
                  : [c, ...d.cards],
              );
            }}
          >
            <label>
              Question
              <input
                required
                name="question"
                maxLength={600}
                defaultValue={editing.question}
              />
            </label>
            <label>
              Explanation
              <textarea name="reason" defaultValue={editing.reason} />
            </label>
            <div className="grid2">
              <label>
                Category
                <input name="group" defaultValue={editing.group} />
              </label>
              <label>
                Answer type
                <select
                  value={editing.kind}
                  onChange={(e) =>
                    edit({ ...editing, kind: e.target.value as Card["kind"] })
                  }
                >
                  {[
                    "binary",
                    "text",
                    "date",
                    "amount",
                    "url",
                    "radio",
                    "checkbox",
                  ].map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </label>
            </div>
            {["radio", "checkbox"].includes(editing.kind) && (
              <label>
                Options separated by commas
                <input
                  name="options"
                  required
                  defaultValue={editing.options.join(", ")}
                />
              </label>
            )}
            {editing.kind === "binary" && (
              <>
                <div className="grid2">
                  <label>
                    Additional price
                    <input
                      type="number"
                      step=".01"
                      min="0"
                      name="price"
                      defaultValue={
                        editing.price === null ? "" : editing.price / 100
                      }
                    />
                  </label>
                  <label>
                    Person-days
                    <input
                      type="number"
                      step=".1"
                      min="0"
                      name="days"
                      defaultValue={editing.days}
                    />
                  </label>
                </div>
                <label className="inline">
                  <input
                    type="checkbox"
                    name="included"
                    defaultChecked={editing.included}
                  />
                  Included in base
                </label>
              </>
            )}
            <label>
              Related requirement
              <select name="item" defaultValue={editing.item}>
                <option value="">None</option>
                {d.items.map((i) => (
                  <option key={i.id} value={i.id}>
                    {i.title}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Related question
              <select name="parent" defaultValue={editing.parent}>
                <option value="">Independent</option>
                {d.cards
                  .filter((c) => c.kind === "binary" && c.id !== editing.id)
                  .map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.question}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              Relationship
              <select name="relation" defaultValue={editing.relation}>
                {[
                  "Follow-up",
                  "Prerequisite",
                  "Alternative",
                  "Incompatible",
                ].map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </label>
            <button className="primary" disabled={busy}>
              Save question
            </button>
          </form>
        </Modal>
      )}
    </div>
  );
}

export function Portal({
  p,
  write,
  busy,
  preview = false,
}: Props & { preview?: boolean }) {
  const { draft: d, state: s } = p;
  const [editing, edit] = useState(""),
    [discuss, talk] = useState(false),
    [anchor, select] = useState("");
  const reduced = useReducedMotion();
  const active = d.cards.filter((c) => s.active.includes(c.id)),
    c =
      active.find((c) => c.id === editing) ||
      active.find((c) => !d.answers[c.id]);
  async function choose(value: string) {
    if (!busy && c && (await write("answer", { id: c.id, value }))) {
      edit("");
      if (value === "Discuss") {
        select(c.id);
        talk(true);
      }
    }
  }
  if (p.stale)
    return (
      <>
        <p role="alert" className="amber">
          {p.stale}
        </p>
        <Versions p={p} write={write} busy={busy} client />
      </>
    );
  const binary = c?.kind === "binary";
  const before =
    s.total === null
      ? null
      : s.total -
        (c && d.answers[c.id] === "Include" && !c.included ? c.price || 0 : 0);
  const after =
    before === null
      ? null
      : c?.included
        ? before
        : c?.price == null
          ? null
          : before + c.price;
  return (
    <section className="review">
      <h1>{d.title}</h1>
      <p>
        Review your preferences. Submitting answers leaves approval for later.
      </p>
      {!p.submitted && (
        <div className="row">
          <small>
            {active.filter((x) => d.answers[x.id]).length} of {active.length}{" "}
            answered
          </small>
          <button
            disabled={!p.undo || busy}
            onClick={async () => {
              if (await write("undo")) edit("");
            }}
          >
            <Undo2 />
            Undo
          </button>
        </div>
      )}
      {c && !p.submitted ? (
        <motion.section
          className="paper card"
          key={c.id}
          drag={binary && !busy ? "x" : false}
          dragConstraints={{ left: 0, right: 0 }}
          dragElastic={0.4}
          dragSnapToOrigin
          dragMomentum={false}
          transition={{ duration: reduced ? 0 : 0.2 }}
          onDragEnd={(e, i) => {
            const dx = i.offset.x;
            if (
              Math.abs(dx) >
                Math.max(46, Math.min(window.innerWidth, 460) * 0.28) ||
              (Math.abs(dx) > 40 && Math.abs(i.velocity.x) > 550)
            )
              choose(dx > 0 ? "Include" : "Exclude");
          }}
        >
          <motion.div
            className="handle"
            drag="y"
            dragConstraints={{ top: 0, bottom: 0 }}
            dragPropagation={false}
            dragMomentum={false}
            onDragEnd={(e, i) => {
              if (i.offset.y > 65) choose("Deferred");
              else if (i.offset.y < -65) talk(true);
            }}
          >
            <GripHorizontal />
          </motion.div>
          <small>{c.group}</small>
          <h2>{c.question}</h2>
          <p>{c.reason}</p>
          {binary && (
            <div className="impact">
              <small>
                {c.included
                  ? "Included in base"
                  : c.price === null
                    ? "Unpriced extra"
                    : "Additional " + money(d, c.price)}{" "}
                · {c.days} person-days
              </small>
              <div className="price">
                {money(d, before)} → {money(d, after)}
              </div>
              {d.budget !== null && after !== null && after > d.budget && (
                <p className="amber">
                  {money(d, after - d.budget)} above the budget you shared.
                </p>
              )}
              {c.parent && (
                <p>
                  Related to {d.cards.find((x) => x.id === c.parent)?.question}{" "}
                  · {c.relation}
                </p>
              )}
              {s.options[c.id] && (
                <p className="error">Conflicts with {s.options[c.id]}</p>
              )}
              {s.unknown.length > 0 && <p>Other extras remain unpriced.</p>}
            </div>
          )}
          <fieldset disabled={busy}>
            {binary ? (
              <div className="grid2">
                <button className="border" onClick={() => choose("Exclude")}>
                  <X />
                  Exclude
                </button>
                <button className="border" onClick={() => choose("Include")}>
                  <Check />
                  Include
                </button>
              </div>
            ) : (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  choose(
                    new FormData(e.currentTarget).getAll("value").join(" | "),
                  );
                }}
              >
                {["checkbox", "radio"].includes(c.kind) ? (
                  c.options.map((v) => (
                    <label key={v} className="inline">
                      <input
                        type={c.kind}
                        name="value"
                        value={v}
                        defaultChecked={d.answers[c.id]
                          ?.split(" | ")
                          .includes(v)}
                      />
                      {v}
                    </label>
                  ))
                ) : (
                  <label>
                    Your answer {c.kind === "amount" && d.currency}
                    <input
                      name="value"
                      required
                      type={c.kind === "amount" ? "number" : c.kind}
                      step="any"
                      defaultValue={d.answers[c.id]}
                    />
                  </label>
                )}
                <button className="primary wide">Save answer</button>
              </form>
            )}
            <div className="grid2">
              <button onClick={() => choose("Discuss")}>
                <MessageCircle />
                Discuss
              </button>
              <button onClick={() => choose("Deferred")}>
                <Clock />
                Decide later
              </button>
            </div>
          </fieldset>
        </motion.section>
      ) : (
        <>
          <h2>{p.submitted ? "Answers submitted" : "Review answers"}</h2>
          {active
            .slice()
            .sort((a, b) =>
              (d.answers[a.id] || "").localeCompare(d.answers[b.id] || ""),
            )
            .map((x) => (
              <div key={x.id} className="questionRow">
                <p>{x.question}</p>
                <strong>{d.answers[x.id]}</strong>
                {!p.submitted && (
                  <button onClick={() => edit(x.id)}>Edit</button>
                )}
              </div>
            ))}
          <Budget p={p} />
          <p>{s.pending.length} unresolved decisions</p>
          {!p.submitted && !preview && (
            <button
              className="primary wide"
              disabled={busy}
              onClick={() => write("submit")}
            >
              Submit answers
            </button>
          )}
        </>
      )}
      {!preview && (
        <>
          <button onClick={() => talk(!discuss)}>
            <MessageCircle />
            Discussion ({p.threads.length})
          </button>
          {discuss && (
            <Discussion
              p={p}
              write={write}
              busy={busy}
              client
              anchor={anchor || c?.id}
            />
          )}
          <Versions p={p} write={write} busy={busy} client />
        </>
      )}
    </section>
  );
}
