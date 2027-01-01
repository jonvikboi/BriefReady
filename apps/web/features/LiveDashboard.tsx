import { useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import {
  ArrowRight,
  CheckCircle2,
  Clock,
  Eye,
  FileText,
  Radio,
  RefreshCw,
  Share2,
  ShieldCheck,
} from "lucide-react";
import { CopyButton, Modal } from "../components/Common";
import {
  api,
  date,
  money,
  Project,
  Props,
  uid,
  whatsappShareUrl,
} from "../lib/api";
import { Budget } from "./Editor";
import { Portal } from "./Review";

export function LiveDashboard({
  p,
  write,
  busy,
  signed,
  liveConnected,
  shareUrl,
  onNewLink,
  onOpenTab,
  onOpenSignIn,
}: Props & {
  signed: boolean;
  liveConnected: boolean;
  shareUrl: string;
  onNewLink: () => Promise<void>;
  onOpenTab: (tab: string) => void;
  onOpenSignIn: () => void;
}) {
  const { draft: d, review: r } = p;
  const summary = p.dashboard;

  const activeIds = r?.ids || d.cards.filter((c) => c.selected).map((c) => c.id);
  const deckCards = d.cards.filter((c) => activeIds.includes(c.id));

  const totalFeatures = summary?.total_features ?? deckCards.length;
  const acceptedCount =
    summary?.accepted_count ??
    deckCards.filter((c) => d.answers[c.id] === "Include").length;
  const rejectedCount =
    summary?.rejected_count ??
    deckCards.filter((c) => d.answers[c.id] === "Exclude").length;
  const deferredCount =
    summary?.deferred_count ??
    deckCards.filter((c) => d.answers[c.id] === "Deferred").length;
  const discussCount =
    summary?.discuss_count ??
    deckCards.filter((c) => d.answers[c.id] === "Discuss").length;
  const pendingCount =
    summary?.pending_count ??
    Math.max(0, totalFeatures - acceptedCount - rejectedCount);
  const progressPct =
    summary?.review_completion_percentage ??
    (totalFeatures > 0
      ? Math.round(((acceptedCount + rejectedCount) / totalFeatures) * 100)
      : 0);

  const [preview, setPreview] = useState<Project>();
  const [previewStack, setPreviewStack] = useState<Project[]>([]);
  const [previewBusy, setPreviewBusy] = useState(false);

  const canNativeShare =
    typeof navigator !== "undefined" && typeof navigator.share === "function";

  const statusLabel = !r
    ? "Not shared yet"
    : r.stale
      ? "Link outdated"
      : r.submitted
        ? "Final review submitted"
        : acceptedCount + rejectedCount + deferredCount + discussCount > 0
          ? "Client review in progress"
          : "Awaiting client review";

  const statusBadgeClass = !r
    ? ""
    : r.stale
      ? "amber"
      : r.submitted
        ? "Confirmed"
        : "Suggested";

  async function openPreview() {
    const previewIds = (r?.ids?.length ? r.ids : activeIds).slice(0, 25);
    if (!previewIds.length) return;
    setPreviewStack([]);
    setPreviewBusy(true);
    try {
      const v = await api<Project>("/projects/" + p.id + "/preview", {
        ids: previewIds,
        key: uid(),
        rev: p.rev,
      });
      setPreview(v);
    } finally {
      setPreviewBusy(false);
    }
  }

  async function previewWrite(
    op: string,
    action?: { id?: string; value?: string },
  ) {
    if (!preview || previewBusy) return;
    if (op === "undo") {
      const prev = previewStack[previewStack.length - 1];
      if (!prev) return;
      setPreviewStack((s) => s.slice(0, -1));
      setPreview(prev);
      return prev;
    }
    setPreviewBusy(true);
    try {
      const previewIds = (r?.ids?.length ? r.ids : activeIds).slice(0, 25);
      const answers = { ...preview.draft.answers };
      if (action?.id) answers[action.id] = action.value || "";
      const v = await api<Project>("/projects/" + p.id + "/preview", {
        ids: previewIds,
        key: uid(),
        rev: p.rev,
        draft: { ...preview.draft, answers },
      });
      setPreviewStack((s) => [...s, preview]);
      const next = { ...v, undo: true };
      setPreview(next);
      return next;
    } finally {
      setPreviewBusy(false);
    }
  }

  const hasEstimatedCost =
    d.base !== null || d.budget !== null || p.state.total !== null;

  return (
    <div className="split">
      <section className="paper">
        <div className="row">
          <h2>Live developer dashboard</h2>
          <div className="inline">
            <span className={"badge " + (liveConnected ? "Confirmed" : "amber")}>
              <Radio />
              {liveConnected ? "Live sync" : "Syncing"}
            </span>
            <span className={"badge " + statusBadgeClass}>{statusLabel}</span>
          </div>
        </div>

        <p>
          {r?.submitted
            ? "Your client submitted their final selections. Review the project summary below or send a version for formal approval."
            : r
              ? "Client swipes appear here automatically. Individual swipes save as preferences until the client submits their final review."
              : "Share a review link so your client can swipe through features on their phone."}
        </p>

        <div className="budget">
          <div className="row">
            <span>Total Features</span>
            <strong>{totalFeatures}</strong>
          </div>
          <div className="row">
            <span>Accepted</span>
            <strong>{acceptedCount}</strong>
          </div>
          <div className="row">
            <span>Rejected</span>
            <strong>{rejectedCount}</strong>
          </div>
          <div className="row">
            <span>Pending</span>
            <strong>
              {pendingCount}
              {(discussCount > 0 || deferredCount > 0) &&
                ` (${[
                  discussCount ? `${discussCount} discuss` : "",
                  deferredCount ? `${deferredCount} later` : "",
                ]
                  .filter(Boolean)
                  .join(", ")})`}
            </strong>
          </div>
          <div className="row">
            <span>Progress</span>
            <div className="price">{Math.round(progressPct)}%</div>
          </div>
          <div
            className="deckProgress"
            style={{ gridColumn: "1 / -1", margin: "6px 0 2px" }}
            aria-hidden
          >
            {deckCards.map((c) => {
              const ans = d.answers[c.id];
              return (
                <i
                  key={c.id}
                  data-state={
                    ans === "Include" || ans === "Exclude"
                      ? "answered"
                      : ans
                        ? "current"
                        : "next"
                  }
                />
              );
            })}
          </div>
          {summary?.last_activity_at && (
            <p>
              <Clock style={{ display: "inline", verticalAlign: "text-bottom", marginRight: 6 }} />
              Last activity: {date(summary.last_activity_at)}
              {summary.last_activity_summary
                ? ` · ${summary.last_activity_summary}`
                : ""}
            </p>
          )}
        </div>

        {hasEstimatedCost && <Budget p={p} />}

        {r?.submitted && (
          <button
            type="button"
            className="primary wide"
            style={{ marginBottom: 18 }}
            onClick={() => onOpenTab("brief")}
          >
            <FileText />
            View Final Project Summary
            <ArrowRight />
          </button>
        )}

        <h3>Client decisions</h3>
        {!deckCards.length ? (
          <p>No features selected for this review yet.</p>
        ) : (
          deckCards.map((c) => {
            const ans = d.answers[c.id] || "Pending";
            const badgeClass =
              ans === "Include"
                ? "Confirmed"
                : ans === "Exclude"
                  ? "error"
                  : ans === "Discuss" || ans === "Deferred"
                    ? "amber"
                    : "";
            return (
              <div className="questionRow row" key={c.id}>
                <div>
                  <strong>{c.question}</strong>
                  {c.reason && <small>{c.reason}</small>}
                  {c.price !== null && (
                    <small>
                      {c.included ? "Included in base" : money(d, c.price)}
                    </small>
                  )}
                </div>
                <span className={"badge " + badgeClass}>
                  {ans === "Include"
                    ? "Accepted"
                    : ans === "Exclude"
                      ? "Excluded"
                      : ans === "Deferred"
                        ? "Decide later"
                        : ans}
                </span>
              </div>
            );
          })
        )}

        <div className="inline" style={{ marginTop: 18 }}>
          {!r?.submitted && (
            <button
              type="button"
              className="border"
              onClick={() => onOpenTab("brief")}
            >
              <FileText />
              View Final Summary
            </button>
          )}
          <button
            type="button"
            className="border"
            onClick={() => onOpenTab("features")}
          >
            Edit Features
          </button>
        </div>
      </section>

      <aside>
        <section className="paper">
          <h2>Share review link</h2>
          {shareUrl && r && !r.stale ? (
            <>
              <QRCodeSVG value={shareUrl} size={160} title="Review QR code" />
              <input
                aria-label="Private link"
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
              <button
                type="button"
                className="border wide"
                style={{ marginTop: 10 }}
                onClick={() => void openPreview()}
              >
                <Eye />
                Preview client experience
              </button>
              <div className="row" style={{ marginTop: 12 }}>
                <small>
                  Expires {new Date(r.expires * 1000).toLocaleDateString()}
                </small>
                <button
                  type="button"
                  className="link"
                  disabled={busy}
                  onClick={async () => {
                    await write("revoke");
                  }}
                >
                  Revoke link
                </button>
              </div>
            </>
          ) : r ? (
            <>
              <p>
                {r.stale
                  ? r.stale
                  : `An active review link is open (expires ${new Date(r.expires * 1000).toLocaleString()}). For security, the secret link URL is only displayed in the browser session that created it.`}
              </p>
              <button
                type="button"
                className="primary wide"
                disabled={busy}
                onClick={() => void onNewLink()}
              >
                <RefreshCw />
                Generate fresh link
              </button>
              <button
                type="button"
                className="border wide"
                style={{ marginTop: 10 }}
                onClick={() => void openPreview()}
              >
                <Eye />
                Preview client experience
              </button>
            </>
          ) : (
            <>
              <p>
                Generate a private link so your client can swipe through{" "}
                {activeIds.length} selected features.
              </p>
              <button
                type="button"
                className="primary wide"
                disabled={busy || !activeIds.length}
                onClick={() => void onNewLink()}
              >
                Create Shareable Link
                <ArrowRight />
              </button>
            </>
          )}
        </section>

        {p.guest && !signed && (
          <section className="paper" style={{ marginTop: 16 }}>
            <div className="inline">
              <ShieldCheck />
              <strong>Temporary guest workspace</strong>
            </div>
            <p>
              {p.guest_expires
                ? `Active until ${new Date(p.guest_expires * 1000).toLocaleDateString()}. `
                : ""}
              Sign in or create an account to save this project permanently,
              access it across devices, or invite collaborators.
            </p>
            <button
              type="button"
              className="border wide"
              onClick={onOpenSignIn}
            >
              Sign in to save permanently
            </button>
          </section>
        )}

        <section className="paper" style={{ marginTop: 16 }}>
          <h2>Recent activity</h2>
          {!(summary?.recent_activity?.length || p.history.length) ? (
            <p>No activity recorded yet.</p>
          ) : (
            (summary?.recent_activity || p.history.slice().reverse())
              .slice(0, 6)
              .map((h, i) => (
                <div className="questionRow" key={String(h.rev) + "-" + i}>
                  <small>
                    {date(String(h.date))} · {String(h.actor)}
                  </small>
                  <p>
                    {String(h.action)} {h.question ? String(h.question) : ""}{" "}
                    {h.value ? String(h.value) : ""}
                  </p>
                </div>
              ))
          )}
        </section>
      </aside>

      {preview && (
        <Modal title="Client swipe preview" close={() => setPreview(undefined)}>
          <p>
            <small>
              Preview only. Decisions here do not affect the shared review.
            </small>
          </p>
          <Portal
            p={preview}
            busy={previewBusy}
            preview
            write={previewWrite}
          />
        </Modal>
      )}
    </div>
  );
}
