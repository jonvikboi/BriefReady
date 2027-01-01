import { useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import {
  ArrowRight,
  Check,
  CheckCircle2,
  Eye,
  Pencil,
  Plus,
  RefreshCw,
  Share2,
  SlidersHorizontal,
  Trash2,
} from "lucide-react";
import { CopyButton, Modal } from "../components/Common";
import {
  api,
  Card,
  Draft,
  Project,
  Props,
  uid,
  money,
  whatsappShareUrl,
} from "../lib/api";
import { Portal } from "./Review";

const minor = (v: FormDataEntryValue | null) =>
  v !== null && String(v).trim() !== "" ? Math.round(Number(v) * 100) : null;

export function FeaturesReview({
  p,
  write,
  busy,
  signed,
  storageDisabled,
  shareUrl,
  onShare,
  onRegenerate,
  onOpenDashboard,
  onOpenTab,
  onOpenSignIn,
}: Props & {
  signed: boolean;
  storageDisabled: boolean;
  shareUrl: string;
  onShare: (cardIds: string[]) => Promise<void>;
  onRegenerate: () => Promise<void>;
  onOpenDashboard: () => void;
  onOpenTab: (tab: string) => void;
  onOpenSignIn: () => void;
}) {
  const { draft: d } = p;
  const featureCards = d.cards.filter((c) => c.kind === "binary");
  const clarificationCards = d.cards.filter((c) => c.kind !== "binary");

  const defaultSelected = () => {
    const flagged = d.cards.filter((c) => c.selected).map((c) => c.id);
    if (flagged.length) return flagged;
    const explicit = featureCards
      .filter((c) => c.source_type === "explicit" || c.source_type === "custom")
      .map((c) => c.id);
    return explicit.length
      ? explicit
      : featureCards.slice(0, 6).map((c) => c.id);
  };

  const [selectedIds, setSelectedIds] = useState<string[]>(defaultSelected);
  const [editing, setEditing] = useState<Card>();
  const [previewProject, setPreviewProject] = useState<Project>();
  const [previewStack, setPreviewStack] = useState<Project[]>([]);
  const [previewBusy, setPreviewBusy] = useState(false);

  // Keep selectedIds synced with available card IDs after regeneration/edits
  const validSelected = selectedIds.filter((id) =>
    d.cards.some((c) => c.id === id),
  );
  const activeSelected =
    validSelected.length || !featureCards.length
      ? validSelected
      : defaultSelected();

  const requestedCards = featureCards.filter(
    (c) => c.source_type !== "recommended",
  );
  const recommendedCards = featureCards.filter(
    (c) => c.source_type === "recommended",
  );

  async function saveCards(cards: Card[], nextSelected?: string[]) {
    const selSet = new Set(nextSelected ?? activeSelected);
    const synced = cards.map((c) => ({ ...c, selected: selSet.has(c.id) }));
    const res = await write("requirements", { draft: { ...d, cards: synced } });
    if (res && nextSelected) setSelectedIds(nextSelected);
    return res;
  }

  function toggleCard(id: string, checked: boolean) {
    if (checked && activeSelected.length >= 25) return;
    const next = checked
      ? [...new Set([...activeSelected, id])]
      : activeSelected.filter((x) => x !== id);
    setSelectedIds(next);
  }

  function selectAllFeatures() {
    const next = featureCards.slice(0, 25).map((c) => c.id);
    setSelectedIds(next);
  }

  function selectExplicitOnly() {
    const next = requestedCards.slice(0, 25).map((c) => c.id);
    setSelectedIds(next);
  }

  async function removeCard(id: string) {
    const nextSel = activeSelected.filter((x) => x !== id);
    await saveCards(
      d.cards.filter((c) => c.id !== id),
      nextSel,
    );
  }

  async function openPreview() {
    if (!activeSelected.length) return;
    setPreviewStack([]);
    if (p.id) {
      setPreviewBusy(true);
      try {
        const v = await api<Project>("/projects/" + p.id + "/preview", {
          ids: activeSelected,
          key: uid(),
          rev: p.rev,
        });
        setPreviewProject(v);
      } finally {
        setPreviewBusy(false);
      }
      return;
    }
    const selectedCards = d.cards
      .filter((c) => activeSelected.includes(c.id))
      .map((c) => ({ ...c, item: "" }));
    const snapDraft: Draft = {
      ...d,
      cards: selectedCards,
      answers: {},
    };
    const calculated = await api<Pick<Project, "state" | "rows">>(
      "/calculate",
      snapDraft,
    );
    setPreviewProject({
      ...p,
      draft: snapDraft,
      state: calculated.state,
      rows: calculated.rows,
      undo: false,
    });
  }

  async function previewWrite(
    op: string,
    action?: { id?: string; value?: string },
  ) {
    if (!previewProject || previewBusy) return;
    if (op === "undo") {
      const prev = previewStack[previewStack.length - 1];
      if (!prev) return;
      setPreviewStack((s) => s.slice(0, -1));
      setPreviewProject(prev);
      return prev;
    }
    setPreviewBusy(true);
    try {
      const answers = { ...previewProject.draft.answers };
      if (action?.id) answers[action.id] = action.value || "";
      if (p.id) {
        const v = await api<Project>("/projects/" + p.id + "/preview", {
          ids: activeSelected,
          key: uid(),
          rev: p.rev,
          draft: { ...previewProject.draft, answers },
        });
        setPreviewStack((s) => [...s, previewProject]);
        const next = { ...v, undo: true };
        setPreviewProject(next);
        return next;
      }
      const nextDraft: Draft = { ...previewProject.draft, answers };
      const calculated = await api<
        Pick<Project, "state" | "rows"> & { answers: Draft["answers"] }
      >("/calculate", nextDraft);
      setPreviewStack((s) => [...s, previewProject]);
      const next: Project = {
        ...previewProject,
        draft: { ...nextDraft, answers: calculated.answers },
        state: calculated.state,
        rows: calculated.rows,
        undo: true,
      };
      setPreviewProject(next);
      return next;
    } finally {
      setPreviewBusy(false);
    }
  }

  const canNativeShare =
    typeof navigator !== "undefined" && typeof navigator.share === "function";

  const renderCardRow = (c: Card, recommended: boolean) => {
    const checked = activeSelected.includes(c.id);
    const limitReached = activeSelected.length >= 25 && !checked;
    return (
      <div className="questionRow" key={c.id}>
        <div>
          <label className="inline">
            <input
              type="checkbox"
              checked={checked}
              disabled={limitReached || busy}
              onChange={(e) => toggleCard(c.id, e.target.checked)}
            />
            <strong>{c.question}</strong>
          </label>
          {c.reason && <p>{c.reason}</p>}
          <div className="inline">
            <span
              className={
                "badge " + (recommended ? "Suggested" : "Confirmed")
              }
            >
              {recommended
                ? checked
                  ? "Accepted recommendation"
                  : "AI recommendation"
                : c.source_type === "custom"
                  ? "Custom feature"
                  : "Requested"}
            </span>
            <small>{c.group}</small>
            {(c.price !== null || c.days > 0 || c.included) && (
              <small>
                {c.included
                  ? "Included in base"
                  : c.price !== null
                    ? money(d, c.price)
                    : ""}{" "}
                {c.days > 0 ? `· ${c.days} person-days` : ""}
              </small>
            )}
          </div>
        </div>
        <div className="inline">
          {recommended && (
            <button
              type="button"
              className={checked ? "border" : ""}
              disabled={limitReached || busy}
              onClick={() => toggleCard(c.id, !checked)}
            >
              <Check aria-hidden />
              {checked ? "Accepted" : "Accept"}
            </button>
          )}
          <button
            type="button"
            aria-label={"Edit " + c.question}
            disabled={busy}
            onClick={() => setEditing(c)}
          >
            <Pencil />
          </button>
          <button
            type="button"
            aria-label={"Remove " + c.question}
            disabled={busy}
            onClick={() => void removeCard(c.id)}
          >
            <Trash2 />
          </button>
        </div>
      </div>
    );
  };

  return (
    <div className="split">
      <section className="paper">
        <div className="row">
          <h2>Suggested features</h2>
          <div className="inline">
            {d.sources.length > 0 && (
              <button
                type="button"
                disabled={busy}
                onClick={async () => {
                  await onRegenerate();
                }}
              >
                <RefreshCw />
                Regenerate
              </button>
            )}
            <button
              type="button"
              className="link"
              disabled={busy}
              onClick={() =>
                setEditing({
                  id: uid(),
                  question: "",
                  reason: "",
                  group: "Custom",
                  item: "",
                  kind: "binary",
                  options: [],
                  price: null,
                  days: 0,
                  included: false,
                  parent: "",
                  relation: "Follow-up",
                  source_type: "custom",
                  selected: true,
                })
              }
            >
              <Plus />
              Add custom feature
            </button>
          </div>
        </div>
        <div className="row">
          <small>
            {activeSelected.length} of {featureCards.length} features selected
            for client swipe review
          </small>
          <div className="inline">
            <button
              type="button"
              className="link"
              disabled={!featureCards.length || busy}
              onClick={selectAllFeatures}
            >
              Select all
            </button>
            {recommendedCards.length > 0 && (
              <button
                type="button"
                className="link"
                disabled={!requestedCards.length || busy}
                onClick={selectExplicitOnly}
              >
                Requested only
              </button>
            )}
          </div>
        </div>

        {!featureCards.length ? (
          <div className="first">
            <p>
              No feature cards generated yet. Add custom features or regenerate
              suggestions from your client message.
            </p>
          </div>
        ) : (
          <>
            {requestedCards.length > 0 && (
              <>
                <div className="inline" style={{ marginTop: 16 }}>
                  <h3>Explicitly requested</h3>
                  <span className="badge Confirmed">
                    <CheckCircle2 /> Selected by default
                  </span>
                </div>
                {requestedCards.map((c) => renderCardRow(c, false))}
              </>
            )}

            {recommendedCards.length > 0 && (
              <>
                <div className="row" style={{ marginTop: 22 }}>
                  <div className="inline">
                    <h3>AI recommendations</h3>
                    <span className="badge Suggested">Optional</span>
                  </div>
                  {recommendedCards.some(
                    (c) => !activeSelected.includes(c.id),
                  ) && (
                    <button
                      type="button"
                      className="link"
                      disabled={busy}
                      onClick={selectAllFeatures}
                    >
                      Accept all
                    </button>
                  )}
                </div>
                <small>
                  Helpful extras inferred from the message. Accept any you want
                  the client to decide on.
                </small>
                {recommendedCards.map((c) => renderCardRow(c, true))}
              </>
            )}
          </>
        )}

        <details style={{ marginTop: 22 }}>
          <summary>
            <SlidersHorizontal />
            Advanced options · Estimates, clarifications &amp; source quotes
          </summary>
          <div style={{ paddingTop: 12 }}>
            <form
              className="toolForm"
              key={[d.title, d.client, d.budget, d.base, d.currency, d.timeline].join()}
              onSubmit={async (e) => {
                e.preventDefault();
                const f = new FormData(e.currentTarget);
                await write("requirements", {
                  draft: {
                    ...d,
                    title: String(f.get("title") || d.title).trim() || d.title,
                    client: String(f.get("client") || ""),
                    timeline: String(f.get("timeline") || ""),
                    currency: String(
                      f.get("currency") || d.currency,
                    ) as Draft["currency"],
                    budget: minor(f.get("budget")),
                    base: minor(f.get("base")),
                  },
                });
              }}
            >
              <div className="grid2">
                <label>
                  Project name
                  <input
                    name="title"
                    maxLength={200}
                    defaultValue={d.title}
                    required
                  />
                </label>
                <label>
                  Client name (private)
                  <input name="client" maxLength={200} defaultValue={d.client} />
                </label>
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
                <label>
                  Target timeline
                  <input
                    name="timeline"
                    placeholder="e.g. 3 weeks"
                    defaultValue={d.timeline}
                  />
                </label>
                <label>
                  Stated budget
                  <input
                    name="budget"
                    type="number"
                    min="0"
                    step="0.01"
                    defaultValue={d.budget === null ? "" : d.budget / 100}
                  />
                </label>
                <label>
                  Base estimate
                  <input
                    name="base"
                    type="number"
                    min="0"
                    step="0.01"
                    defaultValue={d.base === null ? "" : d.base / 100}
                  />
                </label>
              </div>
              <button className="border" disabled={busy}>
                Save configuration
              </button>
            </form>

            {clarificationCards.length > 0 && (
              <>
                <h3>Optional clarifying questions</h3>
                <small>
                  Include any open questions in the client link if needed.
                </small>
                {clarificationCards.map((c) => (
                  <div className="questionRow" key={c.id}>
                    <label className="inline">
                      <input
                        type="checkbox"
                        checked={activeSelected.includes(c.id)}
                        disabled={
                          (activeSelected.length >= 25 &&
                            !activeSelected.includes(c.id)) ||
                          busy
                        }
                        onChange={(e) => toggleCard(c.id, e.target.checked)}
                      />
                      <span>{c.question}</span>
                    </label>
                    {c.reason && <small>{c.reason}</small>}
                  </div>
                ))}
              </>
            )}

            <div className="inline" style={{ marginTop: 14 }}>
              <button
                type="button"
                className="border"
                onClick={() => onOpenTab("analysis")}
              >
                Source quotes &amp; brief editor
              </button>
              {p.id && (
                <>
                  <button
                    type="button"
                    className="border"
                    onClick={() => onOpenTab("review")}
                  >
                    Dependencies &amp; pricing builder
                  </button>
                  <button
                    type="button"
                    className="border"
                    onClick={() => onOpenTab("planner")}
                  >
                    Budget optimizer
                  </button>
                </>
              )}
            </div>
          </div>
        </details>
      </section>

      <aside>
        <section className="paper">
          <h2>Share with client</h2>
          <p>
            {activeSelected.length}{" "}
            {activeSelected.length === 1 ? "feature" : "features"} ready for
            swipe review. Clients open the link on mobile or desktop with no
            sign-in.
          </p>
          {storageDisabled ? (
            <p role="alert" className="amber">
              Persistent storage is unavailable on this deployment. Configure
              Supabase storage to generate shareable client links.
            </p>
          ) : (
            <>
              <button
                type="button"
                className="primary wide"
                disabled={busy || !activeSelected.length}
                onClick={() => void onShare(activeSelected)}
              >
                {busy
                  ? "Creating link…"
                  : p.review && shareUrl
                    ? "Create New Shareable Link"
                    : "Create Shareable Link"}
                <ArrowRight />
              </button>
              <button
                type="button"
                className="border wide"
                style={{ marginTop: 10 }}
                disabled={busy || !activeSelected.length}
                onClick={() => void openPreview()}
              >
                <Eye />
                Preview client experience
              </button>
            </>
          )}

          {shareUrl && (
            <div style={{ marginTop: 18 }}>
              <QRCodeSVG value={shareUrl} size={160} title="Review QR code" />
              <input
                aria-label="Shareable link"
                readOnly
                value={shareUrl}
                onFocus={(e) => e.target.select()}
              />
              <div className="inline" style={{ marginTop: 10 }}>
                <CopyButton label="Copy link" value={shareUrl} />
                <a
                  className="btn border"
                  target="_blank"
                  rel="noopener noreferrer"
                  href={whatsappShareUrl(d.title, shareUrl)}
                >
                  WhatsApp
                </a>
                {canNativeShare && (
                  <button
                    type="button"
                    className="border"
                    onClick={() =>
                      void navigator.share({
                        title: d.title,
                        text: `Review features for ${d.title}`,
                        url: shareUrl,
                      })
                    }
                  >
                    <Share2 />
                    Share
                  </button>
                )}
              </div>
              {p.id && (
                <button
                  type="button"
                  className="link"
                  style={{ marginTop: 10 }}
                  onClick={onOpenDashboard}
                >
                  Open Live Dashboard <ArrowRight />
                </button>
              )}
            </div>
          )}

          {!signed && (
            <p style={{ marginTop: 16 }}>
              <small>
                Guest workspace ·{" "}
                <button
                  type="button"
                  className="link"
                  onClick={onOpenSignIn}
                >
                  Sign in to save permanently
                </button>
              </small>
            </p>
          )}
        </section>
      </aside>

      {editing && (
        <Modal
          title={
            d.cards.some((c) => c.id === editing.id)
              ? "Edit feature"
              : "Add custom feature"
          }
          close={() => setEditing(undefined)}
        >
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              const updated: Card = {
                ...editing,
                question: String(f.get("question") || "").trim(),
                reason: String(f.get("reason") || "").trim(),
                group: String(f.get("group") || editing.group || "Scope").trim(),
                price: minor(f.get("price")),
                days: Number(f.get("days") || 0),
                included: f.has("included"),
                kind: "binary",
              };
              const exists = d.cards.some((c) => c.id === updated.id);
              const nextCards = exists
                ? d.cards.map((c) => (c.id === updated.id ? updated : c))
                : [updated, ...d.cards];
              const nextSel = exists
                ? activeSelected
                : [...new Set([...activeSelected, updated.id])].slice(0, 25);
              if (await saveCards(nextCards, nextSel)) {
                setEditing(undefined);
              }
            }}
          >
            <label>
              Feature name
              <input
                autoFocus
                required
                maxLength={600}
                name="question"
                placeholder="e.g. Wishlist & saved items"
                defaultValue={editing.question}
              />
            </label>
            <label>
              Description
              <textarea
                required
                name="reason"
                placeholder="Short client-friendly explanation of what this feature does."
                defaultValue={editing.reason}
              />
            </label>
            <details>
              <summary>Optional category, price &amp; effort</summary>
              <label>
                Category
                <input name="group" defaultValue={editing.group} />
              </label>
              <div className="grid2">
                <label>
                  Additional price ({d.currency})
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
                Included in base estimate
              </label>
            </details>
            <button className="primary wide" disabled={busy}>
              Save feature
            </button>
          </form>
        </Modal>
      )}

      {previewProject && (
        <Modal
          title="Client swipe preview"
          close={() => setPreviewProject(undefined)}
        >
          <p>
            <small>
              Preview only. Decisions here do not affect the shared review.
            </small>
          </p>
          <Portal
            p={previewProject}
            busy={previewBusy}
            preview
            write={previewWrite}
          />
        </Modal>
      )}
    </div>
  );
}
