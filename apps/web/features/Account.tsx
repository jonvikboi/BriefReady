import { useRouter } from "next/navigation";
import Link from "next/link";
import { useState } from "react";
import {
  Folder,
  MessagesSquare,
  Settings,
  Users,
  LogOut,
  Plus,
  Archive,
  Trash2,
  ArrowRight,
} from "lucide-react";
import { api, date, Project, uid } from "../lib/api";
import { Brand, CopyButton } from "../components/Common";
import { Profile } from "./ProjectTools";
export function Account({
  mode = "login",
  remote,
  done,
}: {
  mode?: string;
  remote: boolean;
  done: (email: string) => void;
}) {
  const [tab, set] = useState(mode),
    [error, fail] = useState(""),
    [busy, work] = useState(false),
    [saved, save] = useState({ email: "", recovery: "" });
  if (saved.recovery)
    return (
      <section>
        <h2>Save your recovery code</h2>
        <p>Keep this private. You’ll need it to reset your password.</p>
        <code>{saved.recovery}</code>
        <CopyButton value={saved.recovery} />
        <button className="primary wide" onClick={() => done(saved.email)}>
          Continue
        </button>
      </section>
    );
  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault();
        work(true);
        fail("");
        try {
          const r = await api<typeof saved>(
            "/auth/" + tab,
            Object.fromEntries(new FormData(e.currentTarget)),
          );
          if (tab === "recover") set("reset");
          else if (r.recovery) save(r);
          else done(r.email);
        } catch (e) {
          fail((e as Error).message);
        } finally {
          work(false);
        }
      }}
    >
      <h1>
        {tab === "login"
          ? "Sign in"
          : tab === "register"
            ? "Create account"
            : "Recover account"}
      </h1>
      <label>
        Email
        <input type="email" name="email" autoComplete="email" required />
      </label>
      {tab === "reset" && (
        <label>
          Recovery code
          <input name="code" required />
        </label>
      )}
      {tab !== "recover" && (
        <label>
          {tab === "reset" ? "New password" : "Password"}
          <input
            name="password"
            type="password"
            minLength={8}
            required
            autoComplete={tab === "login" ? "current-password" : "new-password"}
          />
        </label>
      )}
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      <button className="primary wide" disabled={busy}>
        {tab === "login"
          ? "Sign in"
          : tab === "register"
            ? "Create account"
            : tab === "recover"
              ? "Send recovery code"
              : "Reset password"}
      </button>
      <div className="row">
        <button
          type="button"
          onClick={() => {
            fail("");
            set(tab === "login" ? "register" : "login");
          }}
        >
          {tab === "login" ? "Create account" : "Sign in"}
        </button>
        {tab === "login" && (
          <button
            type="button"
            onClick={() => set(remote ? "recover" : "reset")}
          >
            Forgot password?
          </button>
        )}
      </div>
    </form>
  );
}
export function Dashboard({
  list,
  email,
  guest: guestProp = false,
  page,
  onOpenSignIn,
}: {
  list: Project[];
  email: string;
  guest?: boolean;
  page: string;
  onOpenSignIn?: () => void;
}) {
  const guest = guestProp || email.endsWith("@guest.invalid");
  const router = useRouter();
  const [query, search] = useState(""),
    [filter, show] = useState("Active"),
    [error, fail] = useState("");
  const rows = list
    .filter(
      (p) =>
        (p.draft.title + " " + p.draft.client)
          .toLowerCase()
          .includes(query.toLowerCase()) &&
        p.archived === (filter === "Archived") &&
        (page !== "reviews" || p.review) &&
        (page !== "discussions" || p.threads.length) &&
        (filter !== "Waiting" || (p.review && !p.review.submitted)),
    )
    .sort(
      (a, b) => Number(!!b.review?.submitted) - Number(!!a.review?.submitted),
    );
  async function change(p: Project, op: string) {
    try {
      await api(
        "/projects/" + p.id + op,
        { rev: p.rev, key: uid() },
        op ? "POST" : "DELETE",
      );
      location.reload();
    } catch (e) {
      fail((e as Error).message);
    }
  }
  return (
    <div className="dashboard">
      <nav>
        <Brand />
        <Link
          className="btn"
          href="/projects"
          aria-current={
            page === "dashboard" || page === "projects" ? "page" : undefined
          }
        >
          <Folder /> Projects
        </Link>
        <Link
          className="btn"
          href="/reviews"
          aria-current={page === "reviews" ? "page" : undefined}
        >
          <Users />
          Client reviews
        </Link>
        <Link
          className="btn"
          href="/discussions"
          aria-current={page === "discussions" ? "page" : undefined}
        >
          <MessagesSquare />
          Discussions
        </Link>
        <Link
          className="btn"
          href="/settings"
          aria-current={page === "settings" ? "page" : undefined}
        >
          <Settings />
          Settings
        </Link>
        <small>{guest ? "Guest workspace" : email}</small>
        {email ? (
          <button
            onClick={async () => {
              if (
                guest &&
                !confirm(
                  "Signing out ends access to your guest projects. Continue?",
                )
              )
                return;
              await api("/auth/logout", { email });
              router.replace("/");
            }}
          >
            <LogOut />
            Sign out
          </button>
        ) : (
          <button
            type="button"
            onClick={() =>
              onOpenSignIn ? onOpenSignIn() : router.push("/login")
            }
          >
            Sign in to save
          </button>
        )}
      </nav>
      <main className="content">
        {page === "settings" ? (
          <>
            <h1>Settings</h1>
            <section className="paper settingsPanel">
              <h2>
                <Settings aria-hidden /> Account
              </h2>
              <p>
                {guest
                  ? "Guest access is limited to this browser for up to 7 days."
                  : "Signed in as " + email}
              </p>
              <Profile />
              {!guest && (
                <Link className="btn border" href="/reset">
                  Reset password
                </Link>
              )}
              <p>
                Projects remain saved until you delete them. Anyone with a valid
                review link can respond and acknowledge a version. Revoke links
                from Review.
              </p>
            </section>
          </>
        ) : (
          <>
            <div className="row">
              <h1>
                {page === "reviews"
                  ? "Client reviews"
                  : page === "discussions"
                    ? "Discussions"
                    : "Projects"}
              </h1>
              <Link href="/projects/new" className="btn primary">
                <Plus />
                New project
              </Link>
            </div>
            {error && <p role="alert">{error}</p>}
            {!list.length ? (
              <section className="paper empty">
                <Folder />
                <h2>Paste your first request</h2>
                <p>Your saved briefs will appear here.</p>
                <Link className="btn primary" href="/projects/new">
                  Start a brief
                </Link>
                <Link className="btn" href="/projects/new?example">
                  Try an example
                </Link>
              </section>
            ) : (
              <>
                <div className="row filters">
                  <input
                    type="search"
                    placeholder="Search projects or clients"
                    aria-label="Search"
                    onChange={(e) => search(e.target.value)}
                  />
                  <select
                    aria-label="Status"
                    onChange={(e) => show(e.target.value)}
                  >
                    <option>Active</option>
                    <option>Waiting</option>
                    <option>Archived</option>
                  </select>
                </div>
                {!rows.length && (
                  <p className="paper noResults">No matching projects.</p>
                )}
                {rows.map((p) => (
                  <div className="paper queue" key={p.id}>
                    <Link
                      href={
                        "/projects/" +
                        p.id +
                        "/" +
                        (p.role === "viewer"
                          ? "brief"
                          : page === "discussions"
                            ? "discussions"
                            : page === "reviews"
                              ? "dashboard"
                              : p.review
                                ? "dashboard"
                                : "features")
                      }
                    >
                      <h2>
                        <Folder aria-hidden />
                        {p.draft.title}
                      </h2>
                      <small>
                        {p.draft.client || "No client name"} · {date(p.updated)}
                      </small>
                    </Link>
                    <Link
                      className="btn link"
                      href={
                        "/projects/" +
                        p.id +
                        "/" +
                        (p.role === "viewer"
                          ? "brief"
                          : p.review
                            ? "dashboard"
                            : "features")
                      }
                    >
                      {p.status === "Confirmed"
                        ? "Confirmed"
                        : p.review?.submitted
                          ? "Review answers"
                          : p.review
                            ? "Awaiting replies"
                            : p.state.pending.length + " open decisions"}
                      <ArrowRight />
                    </Link>
                    {p.role === "owner" ? (
                      <div>
                        <button
                          aria-label={p.archived ? "Restore" : "Archive"}
                          onClick={() => change(p, "/archive")}
                        >
                          <Archive />
                        </button>
                        <button
                          aria-label="Delete project"
                          onClick={() =>
                            confirm(
                              "Delete this project and its history permanently?",
                            ) && change(p, "")
                          }
                        >
                          <Trash2 />
                        </button>
                      </div>
                    ) : (
                      <small>{p.role}</small>
                    )}
                  </div>
                ))}
              </>
            )}
          </>
        )}
      </main>
    </div>
  );
}
