import collections
import os
import time

import httpx
from dotenv import load_dotenv

load_dotenv()
from fastapi import APIRouter, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .budget import build_dashboard_summary
from .collaboration import list_discussions
from .deps import (
    GUEST_COOKIE,
    current_actor,
    current_guest_workspace,
    current_user_email,
    extract_bearer,
    verify_guest_session,
    verify_review_link,
)
from .domain import analyse, calculate, lines
from .provider import enhance
from .realtime import broker
from .routes_extended import router as extended_router
from .schemas import Action, Analysis, Auth, Draft, Link
from .services import mutate, new, prune_answers, select, validate, view
from .storage import (
    GUEST_TTL_SECONDS,
    MAX_GUEST_PROJECTS,
    auth,
    claim_guest_projects,
    create_or_get_guest_workspace,
    deny,
    digest,
    get_guest_expiry_for_owner,
    get_project_role,
    issue_session,
    list_accessible_project_ids,
    load,
    remote,
    save,
    secret,
    transaction,
)

app = FastAPI(title="BriefReady", version="1.1")
api = APIRouter(prefix="/api/v1")
origins = [
    o.strip()
    for o in os.getenv("APP_ORIGIN", "http://localhost:3000,http://127.0.0.1:3000").split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "Idempotency-Key", "Last-Event-ID"],
)
hits = collections.defaultdict(list)


def error(status, msg, headers=None):
    return JSONResponse(
        dict(
            code=str(status),
            message=msg,
            fields={},
            retryable=status in [409, 429, 500, 503],
        ),
        status,
        headers=headers,
    )


@app.middleware("http")
async def guard(req: Request, call_next):
    if req.method in ("POST", "PUT", "PATCH", "DELETE"):
        if req.headers.get("origin") and req.headers["origin"] not in origins:
            return error(403, "Invalid origin.")
        raw_body = await req.body()
        if (
            int(req.headers.get("content-length", 0)) > 1500000
            or len(raw_body) > 1500000
        ):
            return error(413, "Request too large.")
        requires_json = req.method in ("POST", "PUT", "PATCH") or len(raw_body) > 0
        if requires_json and not req.headers.get("content-type", "").startswith(
            "application/json"
        ):
            return error(415, "JSON required.")
        path = req.url.path
        if path.endswith("/analyze"):
            group, limit = "analysis", 20
        elif "/auth/" in path:
            group, limit = "auth", 20
        elif path.endswith("/public/reviews/exchange"):
            group, limit = "public_exchange", 20
        elif "/public/reviews" in path:
            group, limit = "public_write", 120
        else:
            group, limit = "write", 200
        key = (req.client.host if req.client else "", group)
        now_ts = time.time()
        hits[key] = [t for t in hits[key] if t > now_ts - 60]
        if len(hits[key]) >= limit:
            return error(
                429,
                "Too many requests. Retry in a minute.",
                headers={"Retry-After": "60"},
            )
        hits[key].append(now_ts)
    response = await call_next(req)
    response.headers.setdefault("Cache-Control", "private, no-store")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response


@app.exception_handler(HTTPException)
async def http_error(req, e):
    return error(e.status_code, e.detail)


@app.exception_handler(RequestValidationError)
async def invalid(req, e):
    return error(422, "Check the input length, type and required fields.")


@app.exception_handler(ValueError)
async def bad(req, e):
    return error(422, str(e) if type(e) == ValueError else "Invalid data.")


@app.exception_handler(Exception)
async def failed(req, e):
    return error(503, "Could not complete this operation. Retry.")


@app.get("/health")
def health():
    return {
        "ok": True,
        "analysis": "configured" if os.getenv("GROQ_API_KEY") else "limited",
        "storage": "postgresql" if os.getenv("DATABASE_URL") else "sqlite",
        "auth": "supabase" if remote() else "local",
    }


@api.post("/analyze", response_model=Draft)
async def analysis(a: Analysis):
    if not a.text.strip():
        deny("Enter a request.", 422)
    custom_title = bool(a.title.strip() and a.title.strip() != "Untitled project")
    return await enhance(analyse(a), custom_title=custom_title)


@api.post("/calculate")
def compute(d: Draft):
    prune_answers(d)
    return dict(state=calculate(d), rows=lines(d), answers=d.answers)


def user(db, req):
    return current_actor(db, req)


AUTH_ALIASES = {
    "signup": "register",
    "signin": "login",
    "signout": "logout",
    "password-reset-request": "recover",
    "password-reset": "reset",
}


@api.post("/auth/guest")
def guest_workspace(req: Request, response: Response):
    """Keep the existing workspace on retry, never replace a signed-in session."""
    with transaction() as db:
        try:
            return {"email": user(db, req)}
        except HTTPException as exc:
            if exc.status_code != 401:
                raise
        email = digest(secret())[:32] + "@guest.invalid"
        lifetime = 7 * 86400
        token = issue_session(db, email, lifetime)
    response.set_cookie("br", token, max_age=lifetime, httponly=True,
                        samesite="lax", secure=origins[0].startswith("https"))
    return {"email": email}


@api.post("/auth/{op}")
def authenticate(op: str, a: Auth, req: Request, response: Response):
    canonical_op = AUTH_ALIASES.get(op, op)
    with transaction() as db:
        if canonical_op == "logout":
            tok = req.cookies.get("br", "") or extract_bearer(req)
            if tok:
                db("delete from sessions where id=?", digest(tok))
            response.delete_cookie("br")
            return {}
        if canonical_op == "recover" and remote():
            supa_key = (
                os.getenv("SUPABASE_SERVER_SECRET")
                or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
                or os.getenv("SUPABASE_ANON_KEY")
                or ""
            )
            httpx.post(
                os.environ["SUPABASE_URL"].rstrip("/") + "/auth/v1/recover",
                headers={"apikey": supa_key},
                json={"email": a.email},
                timeout=10.0,
            )
            return {}
        if canonical_op not in ("login", "register", "reset"):
            deny()
        token, data = auth(db, canonical_op, a)
        claimed_ids: list[str] = []
        guest_tok = req.cookies.get(GUEST_COOKIE, "")
        if guest_tok and canonical_op in ("login", "register"):
            claimed_ids = claim_guest_projects(db, guest_tok, data["email"])
            response.delete_cookie(GUEST_COOKIE)
        response.set_cookie(
            "br",
            token,
            max_age=86400,
            httponly=True,
            samesite="lax",
            secure=origins[0].startswith("https"),
        )
        return {**data, "access_token": token, "claimed_project_ids": claimed_ids}


@api.post("/guest/session")
def start_guest_session(req: Request, response: Response):
    with transaction() as db:
        token, gw = create_or_get_guest_workspace(db, req.cookies.get(GUEST_COOKIE, ""))
        if token:
            response.set_cookie(
                GUEST_COOKIE,
                token,
                max_age=GUEST_TTL_SECONDS,
                httponly=True,
                samesite="lax",
                secure=origins[0].startswith("https"),
            )
        return dict(guest=True, expires_at=gw["expires"])


@api.post("/guest/claim")
def claim_guest_workspace(req: Request, response: Response):
    with transaction() as db:
        email = current_user_email(db, req)
        guest_tok = req.cookies.get(GUEST_COOKIE, "")
        claimed_ids = claim_guest_projects(db, guest_tok, email) if guest_tok else []
        if guest_tok:
            response.delete_cookie(GUEST_COOKIE)
        return dict(claimed_count=len(claimed_ids), project_ids=claimed_ids)


@api.get("/me")
def me(req: Request):
    storage_mode = "postgresql" if os.getenv("DATABASE_URL") else "sqlite"
    with transaction() as db:
        try:
            email = current_user_email(db, req)
            return dict(
                email=email,
                remote=remote(),
                guest=False,
                guest_expires=None,
                storage=storage_mode,
            )
        except HTTPException:
            gw = current_guest_workspace(db, req)
            if gw:
                return dict(
                    email="",
                    remote=remote(),
                    guest=True,
                    guest_expires=gw["expires"],
                    storage=storage_mode,
                )
            return dict(
                email="",
                remote=remote(),
                guest=False,
                guest_expires=None,
                storage=storage_mode,
            )


def workspace_view(db, pid, actor):
    p = load(db, pid, actor)
    open_disc = list_discussions(db, pid, status="open")
    is_guest = p.get("owner", "").startswith("guest:")
    return {
        **view(p),
        "role": get_project_role(db, pid, actor, p["owner"]),
        "guest": is_guest,
        "guest_expires": get_guest_expiry_for_owner(db, p["owner"]) if is_guest else None,
        "dashboard": build_dashboard_summary(p, open_discussions=open_disc),
    }


@api.get("/projects")
def projects(req: Request):
    with transaction() as db:
        actor = user(db, req)
        return [workspace_view(db, k, actor) for k in list_accessible_project_ids(db, actor)]


@api.post("/projects")
def create(a: Action, req: Request):
    with transaction() as db:
        owner = user(db, req)
        if not a.draft:
            deny("Missing draft.", 422)
        p = new(a.draft, owner)
        p["id"] = digest(owner + ":" + a.key)[:32]
        if db("select id from projects where id=?", p["id"]).fetchone():
            return workspace_view(db, p["id"], owner)
        if owner.startswith("guest:") and len(list_accessible_project_ids(db, owner)) >= MAX_GUEST_PROJECTS:
            deny("Guest workspace limit reached. Sign in to create more projects.", 429)
        save(db, p)
        return workspace_view(db, p["id"], owner)


@api.delete("/projects/{pid}")
def delete(pid: str, req: Request, a: Action):
    with transaction() as db:
        p = load(db, pid, user(db, req), required_roles=("owner",))
        if p["rev"] != a.rev:
            deny("Reload before deleting.", 409)
        db("delete from projects where id=?", pid)
        return {}


# Register extended explicit routes BEFORE wildcard /{pid}/{resource} and /{pid}/{op}
api.include_router(extended_router)


@api.get("/projects/{pid}")
@api.get("/projects/{pid}/{resource}")
def project(pid: str, req: Request, resource: str = ""):
    with transaction() as db:
        return workspace_view(db, pid, user(db, req))


def write(db, p, op, a, public=False):
    if a.key in p["keys"]:
        return view(p, public), None, None
    if a.rev != p["rev"]:
        return (
            JSONResponse(
                dict(
                    code="409",
                    message="New activity. Review current terms before retrying.",
                    current=view(p, public),
                    retryable=True,
                    fields={},
                ),
                409,
            ),
            None,
            None,
        )
    result = mutate(db, p, op, a, public)
    save(db, p)
    open_disc = list_discussions(db, p["id"], status="open")
    return {**view(p, public), **result}, dict(p), open_disc


@api.post("/projects/{pid}/{op}")
def change(pid: str, op: str, a: Action, req: Request):
    with transaction() as db:
        roles = ("owner",) if op == "archive" else ("owner", "editor")
        p = load(db, pid, user(db, req), required_roles=roles)
        if op == "preview":
            if a.rev != p["rev"]:
                deny("Project changed. Refresh the preview.", 409)
            s = select(Draft(**p["draft"]), a.ids)
            if a.draft:
                # The builder allows a child to precede its parent in display order.
                s.answers = dict(a.draft.answers)
                prune_answers(s)
                for c in s.cards:
                    if c.id in s.answers:
                        validate(c, s.answers[c.id])
            return dict(draft=s, state=calculate(s))
        out, snap, open_disc = write(db, p, "message" if op == "discussions" else op, a)
    if snap is not None:
        summary = build_dashboard_summary(snap, open_discussions=open_disc)
        broker.publish(snap["id"], f"developer_{op}", snap["rev"], summary)
        out["dashboard"] = summary
    return out


def access(db, key):
    return verify_review_link(db, key)


@api.post("/public/reviews/exchange")
def exchange(a: Link):
    with transaction() as db:
        key = digest(a.token)
        p = access(db, key)
        session = secret()
        db("insert into guests(id, link) values(?,?)", digest(session), key)
        return {**view(p, True), "session": session}


def guest(db, req):
    return verify_guest_session(db, req)


@api.get("/public/reviews")
def read_review(req: Request):
    with transaction() as db:
        return view(guest(db, req), True)


@api.post("/public/reviews/{op}")
def answer(req: Request, op: str, a: Action):
    with transaction() as db:
        out, snap, open_disc = write(db, guest(db, req), op, a, True)
    if snap is not None:
        summary = build_dashboard_summary(snap, open_discussions=open_disc)
        broker.publish(snap["id"], f"client_{op}", snap["rev"], summary)
    return out


app.include_router(api)
