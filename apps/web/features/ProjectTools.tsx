import { useState, useEffect } from "react";
import { api, Project, money } from "../lib/api";

function useResource<T>(path: string) {
  const [data, set] = useState<T>(),
    [error, fail] = useState(""),
    [busy, work] = useState(false);
  useEffect(() => {
    let live = true;
    api<T>(path)
      .then((v) => {
        if (live) set(v);
      })
      .catch((e) => {
        if (live) fail(e.message);
      });
    return () => {
      live = false;
    };
  }, [path]);
  async function update(method: string, body?: object, suffix = "") {
    work(true);
    fail("");
    try {
      await api(path + suffix, body, method);
      set(await api<T>(path));
      return true;
    } catch (e) {
      fail((e as Error).message);
      return false;
    } finally {
      work(false);
    }
  }
  return {
    data,
    busy,
    update,
    status: error ? (
      <p role="alert">{error}</p>
    ) : !data ? (
      <p>Loading…</p>
    ) : null,
  };
}

export function Profile() {
  const { data, busy, update, status } =
    useResource<Record<string, string>>("/profile");
  const [saved, mark] = useState(false);
  return (
    <>
      {status}
      {data && (
        <form
          className="toolForm"
          onChange={() => mark(false)}
          onSubmit={async (e) => {
            e.preventDefault();
            mark(
              await update(
                "PATCH",
                Object.fromEntries(new FormData(e.currentTarget)),
              ),
            );
          }}
        >
          <label>
            Full name
            <input
              name="full_name"
              defaultValue={data.full_name}
              maxLength={120}
            />
          </label>
          <label>
            Organization
            <input
              name="organization"
              defaultValue={data.organization}
              maxLength={160}
            />
          </label>
          <label>
            Time zone
            <input
              required
              name="timezone"
              defaultValue={data.timezone}
              maxLength={80}
            />
          </label>
          <label>
            Bio
            <textarea name="bio" defaultValue={data.bio} maxLength={1000} />
          </label>
          <div className="inline">
            <button className="primary" disabled={busy}>
              Save profile
            </button>
            {saved && <span role="status">Profile saved</span>}
          </div>
        </form>
      )}
    </>
  );
}

const roles = (
  <>
    <option value="viewer">Viewer</option>
    <option value="editor">Editor</option>
  </>
);
type Member = { email: string; role: Project["role"] };
export function Team({ p }: { p: Project }) {
  const { data, busy, update, status } = useResource<{ members: Member[] }>(
    "/projects/" + p.id + "/members",
  );
  const owner = p.role === "owner";
  return (
    <section className="paper toolPanel">
      <h2>Project team</h2>
      <p>
        Editors can change the brief and manage client reviews. Viewers can read
        and export the brief. Both roles have access to project data, including
        internal notes.
      </p>
      {status}
      {owner && data && (
        <form
          className="toolForm"
          onSubmit={async (e) => {
            e.preventDefault();
            const form = e.currentTarget;
            if (await update("POST", Object.fromEntries(new FormData(form))))
              form.reset();
          }}
        >
          <label>
            Collaborator email
            <input required type="email" name="email" maxLength={254} />
          </label>
          <label>
            Access<select name="role">{roles}</select>
          </label>
          <small>
            Access starts immediately for this email address. No invitation
            email is sent. Local accounts do not verify email ownership.
          </small>
          <button className="primary" disabled={busy}>
            Grant access
          </button>
        </form>
      )}
      {data?.members.map((m) => {
        const suffix = "/" + encodeURIComponent(m.email);
        return (
          <div className="row toolRow" key={m.email}>
            <strong>{m.email}</strong>
            {owner && m.role !== "owner" ? (
              <div className="inline">
                <select
                  aria-label={"Role for " + m.email}
                  value={m.role}
                  disabled={busy}
                  onChange={(e) =>
                    update("PATCH", { role: e.target.value }, suffix)
                  }
                >
                  {roles}
                </select>
                <button
                  disabled={busy}
                  onClick={() => {
                    if (confirm("Remove access for " + m.email + "?"))
                      void update("DELETE", undefined, suffix);
                  }}
                >
                  Remove
                </button>
              </div>
            ) : (
              <span>{m.role}</span>
            )}
          </div>
        );
      })}
    </section>
  );
}

type Recommendation = {
  feasible: boolean;
  conflicts: string[];
  message: string;
  estimated_cost_minor: number;
  remaining_budget_minor: number;
  selected_cards: { card_id: string }[];
};
export function Planner({ p }: { p: Project }) {
  const d = p.draft,
    cards = d.cards.filter((c) => c.kind === "binary");
  const [result, set] = useState<Recommendation>(),
    [busy, work] = useState(false),
    [error, fail] = useState("");
  return (
    <section className="paper toolPanel">
      <h2>Budget planner</h2>
      <p>
        Compare yes/no options by priority. This estimate leaves the project and
        client answers unchanged.
      </p>
      <p>Base estimate · {money(d, d.base)}</p>
      {d.base == null || !cards.length ? (
        <p>
          Set a base estimate and add a binary question in Review to compare
          options.
        </p>
      ) : (
        <form
          onChange={() => {
            set(undefined);
            fail("");
          }}
          onSubmit={async (e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            work(true);
            fail("");
            set(undefined);
            try {
              set(
                await api<Recommendation>("/projects/" + p.id + "/optimize", {
                  max_budget_minor: Math.round(Number(f.get("limit")) * 100),
                  mandatory_card_ids: f.getAll("required"),
                  priorities: Object.fromEntries(
                    cards.flatMap((c, i) =>
                      f.get("rank" + i)
                        ? [[c.id, Number(f.get("rank" + i))]]
                        : [],
                    ),
                  ),
                }),
              );
            } catch (e) {
              fail((e as Error).message);
            } finally {
              work(false);
            }
          }}
        >
          <fieldset disabled={busy} className="toolForm">
            <label>
              Budget limit ({d.currency})
              <input
                type="number"
                min="0"
                max="1000000000000"
                step="0.01"
                required
                name="limit"
                defaultValue={d.budget == null ? "" : d.budget / 100}
              />
            </label>
            {cards.map((c, i) => (
              <div key={c.id} className="toolRow row">
                <div>
                  <strong>{c.question}</strong>
                  <br />
                  <small>
                    {c.included ? "Included in base" : money(d, c.price)}
                  </small>
                </div>
                <div className="inline">
                  <label>
                    Priority
                    <select
                      aria-label={"Priority for " + c.question}
                      name={"rank" + i}
                    >
                      <option value="">Default</option>
                      {[1, 2, 3, 4, 5].map((n) => (
                        <option key={n} value={n}>
                          {n}
                          {n === 5 ? " · Highest" : ""}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="inline">
                    <input type="checkbox" name="required" value={c.id} />
                    Required
                  </label>
                </div>
              </div>
            ))}
            <button className="primary">
              {busy ? "Calculating…" : "Compare options"}
            </button>
          </fieldset>
        </form>
      )}
      {error && <p role="alert">{error}</p>}
      {result && (
        <div role="status">
          {result.feasible ? (
            <>
              <h3>Recommended scope</h3>
              <p>
                {money(d, result.estimated_cost_minor)} total ·{" "}
                {money(d, result.remaining_budget_minor)} remaining
              </p>
              {cards.map((c) => (
                <div className="toolRow row" key={c.id}>
                  <span>{c.question}</span>
                  <strong>
                    {result.selected_cards.some((s) => s.card_id === c.id)
                      ? "Include"
                      : !c.included && c.price == null
                        ? "Needs a price"
                        : "Leave out"}
                  </strong>
                </div>
              ))}
            </>
          ) : (
            <>
              <h3>{result.message}</h3>
              {result.conflicts.map((msg, i) => (
                <p key={i}>{msg}</p>
              ))}
            </>
          )}
        </div>
      )}
    </section>
  );
}
