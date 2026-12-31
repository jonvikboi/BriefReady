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

from .app.domain import analyse, calculate, lines
from .app.provider import enhance
from .app.schemas import Action, Analysis, Auth, Draft, Link
from .app.services import mutate, new, respond, select, view
from .app.storage import (
    account,
    auth,
    deny,
    digest,
    load,
    remote,
    save,
    secret,
    transaction,
)

app = FastAPI(title="BriefReady", version="1.0")
api = APIRouter(prefix="/api/v1")
origins = os.getenv("APP_ORIGIN", "http://localhost:3000,http://127.0.0.1:3000").split(
    ","
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)
hits = collections.defaultdict(list)


def error(status, msg):
    return JSONResponse(
        dict(
            code=str(status),
            message=msg,
            fields={},
            retryable=status in [409, 429, 500, 503],
        ),
        status,
    )


@app.middleware("http")
async def guard(req: Request, call_next):
    if req.method in ("POST", "DELETE"):
        if req.headers.get("origin") and req.headers["origin"] not in origins:
            return error(403, "Invalid origin.")
        if not req.headers.get("content-type", "").startswith("application/json"):
            return error(415, "JSON required.")
        if (
            int(req.headers.get("content-length", 0)) > 1500000
            or len(await req.body()) > 1500000
        ):
            return error(413, "Request too large.")
        path = req.url.path
        group = (
            "analysis"
            if path.endswith("/analyze")
            else "auth"
            if "/auth/" in path
            else "write"
        )
        key = (req.client.host if req.client else "", group)
        hits[key] = [t for t in hits[key] if t > time.time() - 60]
        if len(hits[key]) >= (20 if group != "write" else 200):
            return error(429, "Too many requests. Retry in a minute.")
        hits[key].append(time.time())
    response = await call_next(req)
    response.headers["Cache-Control"] = "private, no-store"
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
    }


@api.post("/analyze", response_model=Draft)
async def analysis(a: Analysis):
    if not a.text.strip():
        deny("Enter a request.", 422)
    return await enhance(analyse(a))


@api.post("/calculate")
def compute(d: Draft):
    return dict(state=calculate(d), rows=lines(d))


def user(db, req):
    return account(db, req.cookies.get("br", ""))


@api.post("/auth/{op}")
def authenticate(op: str, a: Auth, req: Request, response: Response):
    with transaction() as db:
        if op == "logout":
            db("delete from sessions where id=?", digest(req.cookies.get("br", "")))
            response.delete_cookie("br")
            return {}
        if op == "recover" and remote():
            httpx.post(
                os.environ["SUPABASE_URL"] + "/auth/v1/recover",
                headers={"apikey": os.environ["SUPABASE_SERVER_SECRET"]},
                json={"email": a.email},
            )
            return {}
        if op not in ("login", "register", "reset"):
            deny()
        token, data = auth(db, op, a)
        response.set_cookie(
            "br",
            token,
            max_age=86400,
            httponly=True,
            samesite="lax",
            secure=origins[0].startswith("https"),
        )
        return data


@api.get("/me")
def me(req: Request):
    with transaction() as db:
        try:
            return dict(email=user(db, req), remote=remote())
        except HTTPException:
            return dict(email="", remote=remote())


@api.get("/projects")
def projects(req: Request):
    with transaction() as db:
        owner = user(db, req)
        return [
            view(load(db, k))
            for (k,) in db(
                "select id from projects where owner=? order by updated desc", owner
            ).fetchall()
        ]


@api.post("/projects")
def create(a: Action, req: Request):
    with transaction() as db:
        owner = user(db, req)
        if not a.draft:
            deny("Missing draft.", 422)
        p = new(a.draft, owner)
        p["id"] = digest(owner + ":" + a.key)[:32]
        if db("select id from projects where id=?", p["id"]).fetchone():
            return view(load(db, p["id"], owner))
        save(db, p)
        return view(p)


@api.get("/projects/{pid}")
@api.get("/projects/{pid}/{resource}")
def project(pid: str, req: Request, resource: str = ""):
    with transaction() as db:
        return view(load(db, pid, user(db, req)))


@api.delete("/projects/{pid}")
def delete(pid: str, req: Request, a: Action):
    with transaction() as db:
        p = load(db, pid, user(db, req))
        if p["rev"] != a.rev:
            deny("Reload before deleting.", 409)
        db("delete from projects where id=?", pid)
        return {}


def write(db, p, op, a, public=False):
    if a.key in p["keys"]:
        return view(p, public)
    if a.rev != p["rev"]:
        return JSONResponse(
            dict(
                code="409",
                message="New activity. Review current terms before retrying.",
                current=view(p, public),
                retryable=True,
                fields={},
            ),
            409,
        )
    result = mutate(db, p, op, a, public)
    save(db, p)
    return {**view(p, public), **result}


@api.post("/projects/{pid}/{op}")
def change(pid: str, op: str, a: Action, req: Request):
    with transaction() as db:
        p = load(db, pid, user(db, req))
        if op == "preview":
            s = select(Draft(**p["draft"]), a.ids)
            if a.draft:
                for c in s.cards:
                    if c.id in a.draft.answers:
                        respond(
                            s,
                            Action(
                                id=c.id, value=a.draft.answers[c.id], rev=0, key=a.key
                            ),
                        )
            return dict(draft=s, state=calculate(s))
        return write(db, p, "message" if op == "discussions" else op, a)


def access(db, key):
    row = db("select project,expires from links where id=?", key).fetchone()
    if not row or row[1] <= time.time():
        deny("This link has expired or was revoked. Request a fresh link.", 410)
    p = load(db, row[0])
    if not p["review"] or p["review"]["link"] != key:
        deny("Link revoked.", 410)
    return p


@api.post("/public/reviews/exchange")
def exchange(a: Link):
    with transaction() as db:
        key = digest(a.token)
        p = access(db, key)
        session = secret()
        db("insert into guests values(?,?)", digest(session), key)
        return {**view(p, True), "session": session}


def guest(db, req):
    row = db(
        "select link from guests where id=?",
        digest(req.headers.get("authorization", "").removeprefix("Bearer ")),
    ).fetchone()
    if not row:
        deny("Review unavailable. Reopen your private invitation.", 410)
    return access(db, row[0])


@api.get("/public/reviews")
def read_review(req: Request):
    with transaction() as db:
        return view(guest(db, req), True)


@api.post("/public/reviews/{op}")
def answer(req: Request, op: str, a: Action):
    with transaction() as db:
        return write(db, guest(db, req), op, a, True)


app.include_router(api)
