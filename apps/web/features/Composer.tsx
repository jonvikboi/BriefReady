import Link from "next/link";
import {
  ArrowRight,
  Clipboard,
  FileText,
  LockKeyhole,
  Plus,
  Trash2,
  Clock3,
  MessageSquareText,
  ArrowDown,
  Check,
  ChevronRight,
  ShieldCheck,
} from "lucide-react";
import { useState, useRef } from "react";
import { Brand } from "../components/Common";
export const sample =
  "I need a modern clothing e-commerce website like Myntra with online payments. My budget is ₹20,000. I need it quickly. I will provide the product photos. Don't include a mobile application.";
export default function Composer({
  signed,
  guest = false,
  start,
  busy,
  error,
  example,
}: {
  signed: boolean;
  guest?: boolean;
  start: (data: object) => void;
  busy: boolean;
  error: string;
  example: boolean;
}) {
  const [text, set] = useState(example ? sample : ""),
    [manual, toggle] = useState(false),
    [word, choose] = useState("quickly"),
    [step, move] = useState(0),
    [extra, include] = useState(false),
    [hint, note] = useState(""),
    ref = useRef<HTMLTextAreaElement>(null);
  function load(value: string) {
    if (!text || text === value || confirm("Replace your current request?")) {
      set(value);
      note("");
      ref.current?.focus();
    }
  }
  return (
    <>
      <header className={signed ? "" : "homeHead"}>
        <div className="wrap row">
          <Brand />
          <div className="inline">
            {!signed && (
              <a className="btn tourLink" href="#guide">
                How it works <ArrowDown />
              </a>
            )}
            <button onClick={() => load(sample)}>
              <FileText />
              Try an example
            </button>
            <Link
              className="btn border"
              href={signed || guest ? "/dashboard" : "/login"}
            >
              {signed || guest ? "Projects" : "Sign in"}
            </Link>
          </div>
        </div>
      </header>
      <div className={signed ? "newProject" : "vista"}>
        <main className={"wrap entry " + (signed ? "signed" : "")}>
          <section>
            {signed ? (
              <h1>New project</h1>
            ) : (
              <>
                <h1>
                  What did the client
                  <br /> actually <em>ask for?</em>
                </h1>
                <p className="lead">
                  Turn a client message into a clear brief, with every
                  requirement linked to their exact words.
                </p>
              </>
            )}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!text.trim()) {
                  note("Enter a client request first.");
                  ref.current?.focus();
                  return;
                }
                const data = Object.fromEntries(new FormData(e.currentTarget));
                start({
                  ...data,
                  title: String(data.title || "").trim() || "Untitled project",
                  text,
                  manual,
                });
              }}
            >
              <div className="row">
                <label htmlFor="request">
                  <MessageSquareText />
                  Client request
                </label>
                <button
                  className="link"
                  type="button"
                  onClick={async () => {
                    try {
                      load(
                        (await navigator.clipboard.readText()).slice(0, 12000),
                      );
                    } catch {
                      note("Long press or use your keyboard to paste.");
                      ref.current?.focus();
                    }
                  }}
                >
                  <Clipboard />
                  Paste
                </button>
              </div>
              <div className="composer">
                <textarea
                  id="request"
                  ref={ref}
                  required
                  maxLength={12000}
                  value={text}
                  onChange={(e) => {
                    note("");
                    set(e.target.value);
                  }}
                  placeholder="Paste a message from WhatsApp, email, or a call transcript…"
                />
                <div className="row">
                  <small>
                    {hint || text.length.toLocaleString() + " / 12,000"}
                  </small>
                  <button
                    type="button"
                    disabled={!text}
                    onClick={() => load("")}
                  >
                    <Trash2 />
                    Clear
                  </button>
                </div>
              </div>
              <details>
                <summary>
                  <Plus />
                  Add project details
                </summary>
                <label>
                  Project title
                  <input name="title" maxLength={200} />
                </label>
                <label>
                  Client name
                  <input name="client" />
                </label>
              </details>
              <button disabled={busy} aria-busy={busy} className="primary wide">
                {busy
                  ? manual
                    ? "Preparing draft…"
                    : "Generating features…"
                  : manual
                    ? "Create manual draft"
                    : "Generate Features"}{" "}
                <ArrowRight />
              </button>
              {busy && (
                <p role="status">
                  {manual
                    ? "Creating your draft…"
                    : "Analysing your request and preparing the brief. This can take a few seconds."}
                </p>
              )}
              {error && (
                <p role="alert" style={{ color: "#a22727" }}>
                  {error} Your text is still here. Try again or use manual mode.
                </p>
              )}
              <div className="privacy">
                <LockKeyhole />
                <small>
                  Review or redact sensitive details first.{" "}
                  {manual
                    ? "No AI processing."
                    : "Analysis may send this text to Groq."}{" "}
                  <button
                    className="link"
                    type="button"
                    aria-pressed={manual}
                    onClick={() => toggle(!manual)}
                  >
                    {manual ? "Use analysis" : "Use manual mode"}
                  </button>
                </small>
              </div>
            </form>
          </section>
          {!signed && (
            <aside className="examples" aria-label="Example analysis">
              <div className="sheet">
                <div className="tape" />
                <div className="caption">
                  <MessageSquareText />
                  Client message <small>Example</small>
                </div>
                <blockquote>
                  “Make it{" "}
                  <button
                    className="stroke"
                    aria-pressed={word === "modern"}
                    onClick={() => choose("modern")}
                  >
                    modern
                  </button>{" "}
                  and launch{" "}
                  <button
                    className="stroke"
                    aria-pressed={word === "quickly"}
                    onClick={() => choose("quickly")}
                  >
                    quickly
                  </button>
                  .”
                </blockquote>
                <small>Choose an underlined word to explore.</small>
              </div>
              <div className="answerNote">
                <svg
                  className="inkArrow"
                  viewBox="0 0 88 94"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="3"
                  strokeLinecap="round"
                  aria-hidden="true"
                >
                  <path d="M8 4C-5 52 17 89 77 76m-14-9 17 8-13 14" />
                </svg>
                <span className="badge amber">
                  <Clock3 /> Unclear
                </span>
                <h2 aria-live="polite">
                  {word === "quickly"
                    ? "What date do you need it live?"
                    : "Which examples capture the look you want?"}
                </h2>
                <button
                  className="link"
                  onClick={() => load("Make it modern and launch quickly.")}
                >
                  Try this example <ArrowRight />
                </button>
              </div>
            </aside>
          )}
        </main>
      </div>
      {!signed && (
        <section id="guide" className="guide wrap" aria-label="How it works">
          <div>
            <small>How it works</small>
            <h2>From first message to agreed scope.</h2>
            {[
              "Trace each requirement",
              "Ask the right questions",
              "Show the cost of changes",
            ].map((name, n) => (
              <button
                key={name}
                aria-pressed={step === n}
                onClick={() => move(n)}
              >
                <span>0{n + 1}</span>
                {name}
                <ChevronRight />
              </button>
            ))}
          </div>
          <article className="paper" aria-live="polite">
            <small>Clothing shop · Example</small>
            {step === 0 ? (
              <>
                <blockquote>
                  “I need a modern clothing e-commerce website like Myntra with{" "}
                  <mark>online payments</mark>.”
                </blockquote>
                <div className="inline">
                  <Check /> Online payments
                </div>
                <p>
                  Each confirmed requirement points back to the words your
                  client used.
                </p>
              </>
            ) : step === 1 ? (
              <>
                <blockquote>
                  “I need it <mark>quickly</mark>.”
                </blockquote>
                <h3>What date do you need the shop live, and is that fixed?</h3>
                <p>
                  Copy the open questions or send selected decisions in a
                  private review.
                </p>
              </>
            ) : (
              <>
                <h3>Add order tracking?</h3>
                <p>
                  Customers could check where their order is after dispatch.
                </p>
                <label className="inline">
                  <input
                    type="checkbox"
                    checked={extra}
                    onChange={(e) => include(e.target.checked)}
                  />
                  Include tracking for ₹3,000 and 3 person-days
                </label>
                <div className="price">{extra ? "₹21,000" : "₹18,000"}</div>
                <p>
                  {extra
                    ? "₹1,000 above the stated budget."
                    : "₹2,000 below the stated budget."}
                </p>
              </>
            )}
            <button className="link" onClick={() => load(sample)}>
              Load the full request <ArrowRight />
            </button>
          </article>
        </section>
      )}
      <footer className="wrap row">
        <small>BriefReady by 141 coders</small>
        <Link className="btn link" href="/swipe">
          Try a swipe review <ArrowRight />
        </Link>
        <small className="inline">
          <ShieldCheck />
          {signed ? "Signed in" : "Create a private review link without an account"}
        </small>
      </footer>
    </>
  );
}
