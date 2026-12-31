from typing import Literal
import os, secrets, time, hashlib, json
from pathlib import Path
from collections import defaultdict
from dotenv import load_dotenv
from fastapi import FastAPI, Request, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from pydantic import BaseModel, Field, ValidationError
from analysis_engine import analyze, Item

load_dotenv()
app = FastAPI()
db = create_engine(
    os.getenv("DATABASE_URL") or "sqlite:///./briefready.db", pool_pre_ping=True
)


def run(c, q, **params):
    if c.dialect.name == "postgresql" and not q.startswith("create schema"):
        c.exec_driver_sql("SET LOCAL search_path TO briefready_private")
    return c.execute(text(q), params)


with db.begin() as c:
    if db.dialect.name == "postgresql":
        run(c, "create schema if not exists briefready_private")
    for stmt in [
        "accounts (id text primary key, email text unique, password text)",
        "sessions (id text primary key, account text, expiry bigint)",
        "projects (id text primary key, owner text, customer text, token text, expires bigint, rev integer, data text)",
    ]:
        run(c, "CREATE TABLE IF NOT EXISTS " + stmt)
ph = PasswordHasher()


def uid():
    return secrets.token_urlsafe(24)


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def check(ok, msg="Access denied", code=403):
    if not ok:
        raise HTTPException(code, msg)


def now():
    return int(time.time())


limits = defaultdict(int)


@app.middleware("http")
async def protect(req: Request, next):
    if req.method == "POST":
        if (
            req.headers.get("x-brief") != "1"
            or req.headers.get("sec-fetch-site") == "cross-site"
        ):
            return JSONResponse({"detail": "Origin rejected"}, 403)
        if int(req.headers.get("content-length", "0")) > 900000:
            return JSONResponse({"detail": "Too large"}, 413)
        k = (req.client.host, now() // 60, req.url.path)
        limits[k] += 1
        if limits[k] > (12 if req.url.path in ["/api/auth", "/api/create"] else 120):
            return JSONResponse({"detail": "Please retry in one minute"}, 429)
        if len(limits) > 10000:
            limits.clear()
    r = await next(req)
    r.headers.update(
        {
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Cache-Control": "no-store",
        }
    )
    return r


def session(c, req, res=None, account=None):
    row = (
        run(
            c,
            "select * from sessions where id=:s and expiry>:t",
            s=digest(req.cookies.get("br", "")),
            t=now(),
        )
        .mappings()
        .first()
    )
    if account is None and row:
        return row["account"]
    check(res is not None, "Reload to start a session", 401)
    token = uid()
    id = account or uid()
    run(
        c,
        "insert into sessions values(:s,:a,:t)",
        s=digest(token),
        a=id,
        t=now() + 2592000,
    )
    res.set_cookie(
        "br",
        token,
        httponly=True,
        secure=os.getenv("SECURE_COOKIE") == "1",
        samesite="lax",
        max_age=2592000,
    )
    return id


def email(c, u):
    return run(c, "select email from accounts where id=:id", id=u).scalar()


@app.get("/api/me")
def me(request: Request, response: Response):
    with db.begin() as c:
        u = session(c, request, response)
        projects = []
        for r in run(
            c,
            "select * from projects where owner=:u or customer=:u order by rev desc",
            u=u,
        ).mappings():
            d = json.loads(r["data"])
            projects.append(
                dict(id=r["id"], title=d["title"], stage=d["stage"], rev=r["rev"])
            )
        return dict(email=email(c, u), projects=projects)


class Auth(BaseModel):
    action: str
    email: str = ""
    password: str = Field(default="", max_length=256)


@app.post("/api/auth")
def auth(b: Auth, request: Request, response: Response):
    with db.begin() as c:
        old = session(c, request)
        e = b.email.lower().strip()
        if b.action == "logout":
            u = uid()
        else:
            check(
                "@" in e and len(e) < 255 and len(b.password) >= 8,
                "Supply an email and at least 8 password characters.",
                400,
            )
            if b.action == "register":
                u = old if not email(c, old) else uid()
                try:
                    run(
                        c,
                        "insert into accounts values(:id,:e,:p)",
                        id=u,
                        e=e,
                        p=ph.hash(b.password),
                    )
                except IntegrityError:
                    raise HTTPException(409, "Account exists")
            else:
                a = (
                    run(c, "select * from accounts where email=:e", e=e)
                    .mappings()
                    .first()
                )
                try:
                    check(a and ph.verify(a["password"], b.password), "Invalid sign-in")
                except VerifyMismatchError:
                    raise HTTPException(403, "Invalid sign-in")
                u = a["id"]
        run(
            c,
            "delete from sessions where id=:s",
            s=digest(request.cookies.get("br", "")),
        )
        session(c, request, response, u)
    return {"ok": True}


class Source(BaseModel):
    source: str = Field(min_length=1, max_length=15000)
    title: str = Field(default="", max_length=100)
    ai: bool = False
    listing: bool = False


@app.post("/api/create")
def create(b: Source, request: Request):
    check(b.source.strip(), "Paste a request first", 400)
    with db.begin() as c:
        u = session(c, request)
        if b.listing:
            check(email(c, u), "Sign in to publish")
    a = analyze(b.source, b.ai)
    d = dict(
        **a,
        title=b.title.strip() or "Untitled project",
        source=b.source,
        base=None,
        notes="",
        answers={},
        messages=[],
        history=[],
        submitted=False,
        stage="Listed" if b.listing else "Draft",
        client=False,
        developer=False,
    )
    id = uid()
    with db.begin() as c:
        run(
            c,
            "insert into projects values(:i,:o,:u,NULL,0,1,:d)",
            i=id,
            o=None if b.listing else u,
            u=u if b.listing else None,
            d=json.dumps(d),
        )
    return dict(id=id)


@app.get("/api/market")
def market(request: Request):
    with db.begin() as c:
        u = session(c, request)
        return [
            dict(
                id=r["id"],
                title=d["title"],
                source=d["source"],
                budget=d["budget"],
                currency=d["currency"],
            )
            for r in run(
                c, "select * from projects where owner is null and customer !=:u", u=u
            ).mappings()
            for d in [json.loads(r["data"])]
        ]


def lookup(c, id, req):
    r = run(c, "select * from projects where id=:i", i=id).mappings().first()
    check(r, "Project unavailable", 404)
    token = req.headers.get("x-review", "")
    if token:
        check(
            r["token"] == digest(token) and r["expires"] > now(),
            "Link expired or revoked",
            410,
        )
        role = "client"
    else:
        u = session(c, req)
        role = "owner" if r["owner"] == u else "customer" if r["customer"] == u else ""
        check(role)
    return r, json.loads(r["data"]), role


def active(d):
    a = d["answers"]
    return [
        i
        for i in d["items"]
        if not i["depends"] or a.get(i["depends"], {}).get("action") == "Yes"
    ]


def cards(d):
    return sorted(
        [i for i in active(d) if i["share"] and i["question"]],
        key=lambda i: -i["priority"],
    )


def summary(d):
    a = d["answers"]
    picked = [i for i in active(d) if a.get(i["id"], {}).get("action") == "Yes"]
    extra = sum(i["cost"] for i in picked)
    total = None if d["base"] is None else d["base"] + extra
    risks = []
    if total != None and d["budget"] != None and total > d["budget"]:
        risks.append("Over stated budget by " + str(total - d["budget"]))
    if (d["base"] != None or extra) and not d["currency"]:
        risks.append("Set the currency.")
    if extra and total == None:
        risks.append("Set the base estimate.")

    def yes(i):
        return a.get(i["id"], {}).get("action")

    def included(i):
        return yes(i) == "Yes" or (i["status"] == "Confirmed" and not yes(i))

    inc = {i["label"].casefold() for i in active(d) if included(i)}
    exc = {
        i["label"].casefold()
        for i in active(d)
        if yes(i) == "No" or i["status"] == "Excluded" and not yes(i)
    }
    for x in inc & exc:
        risks.append("Conflicting scope: " + x)
    if "order history" in inc and "database" in exc:
        risks.append(
            "Order history needs a storage solution. Resolve the database exclusion."
        )
    if "online payments" in exc and "upi payments" in inc:
        risks.append("UPI conflicts with excluding online payments.")
    for i in active(d):
        if i["required"] and yes(i) == "No":
            risks.append("Required item rejected: " + i["label"])
    pending = [
        i["id"]
        for i in active(d)
        if yes(i) in ["Discuss", "Later"]
        or not yes(i)
        and (i["question"] or i["status"] in ["Missing", "Unclear", "Suggested"])
    ]
    # Treat each selected parent and its follow-ups as one cost group.
    # Search the cheapest set of optional removals that meets the shortfall.
    proposal = []
    if total is not None and d["budget"] is not None and total > d["budget"]:
        groups = {}
        for i in picked:
            groups.setdefault(i["depends"] or i["id"], []).append(i)
        candidates = [
            (
                sum(x["cost"] for x in g),
                sum(x["priority"] for x in g),
                next(x["label"] for x in g if not x["depends"]),
            )
            for g in groups.values()
            if not any(x["required"] for x in g) and any(x["cost"] for x in g)
        ]
        dp = {0: (0, [])}
        for price, score, label in candidates:
            for penalty, (saved, names) in list(dp.items()):
                if dp.get(penalty + score, (-1,))[0] < saved + price:
                    dp[penalty + score] = (saved + price, names + [label])
        for penalty, (saved, names) in sorted(dp.items()):
            if saved >= total - d["budget"]:
                proposal = names
                break
    return dict(
        proposal=proposal,
        extra=extra,
        total=total,
        days=sum(i["days"] for i in picked),
        risks=risks,
        pending=pending,
        readiness=round(100 * (len(active(d)) - len(pending)) / max(1, len(active(d)))),
    )


def view(r, d, role):
    d["brief"] = document(
        {**d, "items": [i for i in d["items"] if i["share"] or role == "owner"]}
    )
    out = {
        **d,
        "id": r["id"],
        "role": role,
        "rev": r["rev"],
        "expires": r["expires"],
        "assigned": bool(r["owner"]),
        "listed": bool(r["customer"]),
        "summary": summary(d),
    }
    if role != "owner" and r["owner"]:
        out.pop("source")
        out.pop("mode")
        out["items"] = [{**i, "quote": ""} for i in d["items"] if i["share"]]
        out["history"] = [
            {k: h[k] for k in ["version", "time", "brief"]} for h in d["history"]
        ]
    return out


@app.get("/api/p/{id}")
def get(id: str, request: Request):
    with db.begin() as c:
        return view(*lookup(c, id, request))


class Edit(BaseModel):
    rev: int = 0
    action: str
    data: dict = {}


class Draft(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    items: list[Item] = Field(min_length=1, max_length=130)
    base: int | None = Field(default=None, ge=0, le=10**10)
    budget: int | None = Field(default=None, ge=0, le=10**10)
    currency: Literal["INR", "USD", "GBP", "EUR", ""] = ""
    notes: str = Field(default="", max_length=10000)


def reset(d):
    d.update(client=False, developer=False, submitted=False, stage="Draft")


def document(d):
    s = summary(d)
    sections = {
        "Deliverables": [],
        "Agreed details": [],
        "Excluded": [],
        "To be confirmed": [],
    }
    for i in active(d):
        a = d["answers"].get(i["id"], {})
        name = i["label"]
        if i["id"] in s["pending"]:
            sections["To be confirmed"].append(i["question"] or name)
        elif a.get("action") == "No" or not a and i["status"] == "Excluded":
            sections["Excluded"].append(name)
        elif a.get("value"):
            sections["Agreed details"].append(name + " — " + a["value"])
        elif i["category"] in ["Deliverable", "Pages", "Tracking", "Payment"]:
            sections["Deliverables"].append(
                "[x] " + name if i["done"] else "[ ] " + name
            )
        else:
            sections["Agreed details"].append(name)

    def money(n):
        return d["currency"] + " " + str(n) if n != None else "To be confirmed"

    return (
        "# "
        + d["title"]
        + "\n\nBudget: "
        + money(d["budget"])
        + "\nEstimate: "
        + money(s["total"])
        + "\nAdditional effort: "
        + str(s["days"])
        + " days\n"
        + "".join(
            "\n## " + k + "\n" + "".join("- " + v + "\n" for v in vals)
            for k, vals in sections.items()
            if vals
        )
        + "\n"
        + d["notes"]
    )


@app.post("/api/p/{id}")
def change(id: str, b: Edit, request: Request):
    act = b.action
    m = b.data
    with db.begin() as c:
        if act == "claim":
            u = session(c, request)
            check(email(c, u), "Sign in first")
            check(
                run(
                    c,
                    "update projects set owner=:u, rev=rev+1 where id=:i and customer!=:u and owner is null",
                    i=id,
                    u=u,
                ).rowcount,
                "Already assigned",
                409,
            )
        r, d, role = lookup(c, id, request)
        if act != "claim":
            check(
                b.rev == r["rev"],
                "Project changed. Refresh to load the latest version.",
                409,
            )
        owner = role == "owner"
        token = r["token"]
        expires = r["expires"]
        new = None
        if act == "claim":
            reset(d)
        elif act == "delete":
            check(owner and not r["customer"] or role == "customer" and not r["owner"])
            check(
                run(
                    c, "delete from projects where id=:i and rev=:r", i=id, r=r["rev"]
                ).rowcount,
                "Refresh",
                409,
            )
            return {}
        elif act == "release":
            check(role == "customer" and r["owner"] and not d["history"])
            d = dict(
                **analyze(d["source"]),
                source=d["source"],
                title=d["title"],
                base=None,
                notes="",
                answers={},
                messages=[],
                history=[],
                submitted=False,
                stage="Listed",
                client=False,
                developer=False,
            )
            check(
                run(
                    c,
                    "update projects set owner=NULL, token=NULL,expires=0,rev=rev+1,data=:d where id=:i and rev=:r",
                    i=id,
                    r=r["rev"],
                    d=json.dumps(d),
                ).rowcount,
                "Refresh",
                409,
            )
            return {}
        elif act == "share":
            check(owner and not r["customer"])
            new = uid()
            token = digest(new)
            expires = now() + (86400 if m.get("short") else 604800)
        elif act == "revoke":
            check(owner)
            token = None
            expires = 0
        elif act == "message":
            msg = str(m.get("message", "")).strip()
            check(0 < len(msg) <= 2000, "Invalid message", 400)
            d["messages"].append(
                dict(author="Developer" if owner else "Client", text=msg, time=now())
            )
        elif act == "revise":
            check(owner and d["stage"] == "Approved")
            reset(d)
        else:
            check(
                d["stage"] not in ["Approved", "Listed"], "Start a revision first", 409
            )
            if act == "save":
                check(owner)
                try:
                    edit = Draft.model_validate(m)
                except ValidationError:
                    raise HTTPException(
                        400, "Check amounts, questions and empty requirements"
                    )
                ids = {i.id for i in edit.items}
                check(len(ids) == len(edit.items), "Duplicate item", 400)
                old = {i["id"]: i for i in d["items"]}
                for i in edit.items:
                    check(
                        not i.quote or i.quote in d["source"],
                        "Quote missing from source",
                        400,
                    )
                    if i.kind in ["choice", "multi"]:
                        check(
                            i.options
                            and all(
                                o.strip() and len(o) < 100 and "," not in o
                                for o in i.options
                            ),
                            "Add valid choices",
                            400,
                        )
                    if i.depends:
                        check(
                            any(
                                j.id == i.depends
                                and j.kind == "yes"
                                and j.share
                                and j.question
                                and not j.depends
                                for j in edit.items
                            )
                            and i.depends != i.id,
                            "Choose a top-level yes/no parent",
                            400,
                        )
                    if i.status in ["Missing", "Unclear", "Suggested"]:
                        check(
                            i.question.strip(),
                            "Add a question for each open decision.",
                            400,
                        )
                    if not i.share:
                        check(
                            i.status in ["Suggested", "Missing", "Unclear"],
                            "Only open questions can be hidden.",
                            400,
                        )
                d.update(edit.model_dump())
                d["answers"] = {
                    i["id"]: d["answers"][i["id"]]
                    for i in d["items"]
                    if i["id"] in d["answers"] and old.get(i["id"]) == i
                }
                reset(d)
            elif act == "answer":
                check(not owner)
                item = next((i for i in cards(d) if i["id"] == m.get("id")), None)
                check(item, "Question not active", 400)
                key = item["id"]
                answer = m.get("action")
                value = str(m.get("value", "")).strip()[:600]
                if answer == "Undo":
                    d["answers"].pop(key, None)
                else:
                    check(
                        answer in ["Yes", "No", "Discuss", "Later"],
                        "Invalid answer",
                        400,
                    )
                    if item["kind"] != "yes" and answer in ["Yes", "No"]:
                        check(answer == "Yes" and value, "Enter a response", 400)
                        if item["kind"] in ("choice", "multi"):
                            check(
                                all(x in item["options"] for x in value.split(", "))
                                and (
                                    item["kind"] == "multi" or value in item["options"]
                                ),
                                "Choose a listed option",
                                400,
                            )
                        if item["kind"] == "date":
                            from datetime import date

                            try:
                                date.fromisoformat(value)
                            except ValueError:
                                raise HTTPException(400, "Invalid date")
                        if item["kind"] == "amount":
                            import re

                            check(
                                re.fullmatch(r"\d+(?:\.\d{1,2})?", value),
                                "Invalid amount",
                                400,
                            )
                    d["answers"][key] = dict(
                        action=answer,
                        value=value
                        if answer == "Yes" and item["kind"] != "yes"
                        else "",
                    )
                reset(d)
                d["stage"] = "Reviewing"
            elif act == "submit":
                check(not owner)
                d.update(submitted=True, stage="Reviewed")
            elif act == "approve":
                s = summary(d)
                check(
                    not s["pending"] and not s["risks"] and d["submitted"],
                    "Resolve open issues and submit the review first.",
                    409,
                )
                d["developer" if owner else "client"] = True
                if d["client"] and d["developer"]:
                    d["stage"] = "Approved"
                    d["history"].append(
                        dict(
                            version=len(d["history"]) + 1,
                            time=now(),
                            brief=document(d),
                            items=d["items"],
                            answers=d["answers"],
                        )
                    )
            else:
                raise HTTPException(400, "Unknown action")
            valid = {i["id"] for i in active(d)}
            d["answers"] = {k: v for k, v in d["answers"].items() if k in valid}
        check(
            run(
                c,
                "update projects set data=:d,rev=rev+1,token=:t,expires=:e where id=:i and rev=:rev",
                i=id,
                d=json.dumps(d),
                rev=r["rev"],
                t=token,
                e=expires,
            ).rowcount,
            "Refresh and retry",
            409,
        )
        return {"token": new}


@app.get("/api/health")
def health():
    return {"ok": True, "ai": bool(os.getenv("GROQ_API_KEY"))}


@app.post("/api/compare")
def compare(b: Source):
    return analyze(b.source, False)


out = Path(__file__).parent / "web" / "out"
if out.exists():
    app.mount("/", StaticFiles(directory=out, html=True))
