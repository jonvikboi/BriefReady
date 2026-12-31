import datetime
import re
import time

from .domain import calculate, lines, now, subject
from .schemas import Draft, Evidence, Item, Source, uid
from .storage import deny, digest, secret


def new(d, owner):
    calculate(d)
    return dict(
        id=uid(),
        owner=owner,
        rev=0,
        updated=now(),
        draft=d.model_dump(),
        review=None,
        versions=[],
        threads=[],
        history=[],
        changes=[],
        keys=[],
        archived=False,
    )


def view(p, public=False):
    d = Draft(**p["draft"])
    r = p["review"]
    vs = p["versions"]
    status = (
        vs[-1]["status"]
        if vs and vs[-1]["rows"] == lines(d) and vs[-1]["title"] == d.title
        else "Draft"
    )
    if public:
        if not r:
            deny("Review revoked.", 410)
        snapshot = Draft(**r["draft"])
        return dict(
            rev=p["rev"],
            draft=r["draft"],
            state=calculate(snapshot),
            submitted=r["submitted"],
            stale=r["stale"],
            undo=bool(r["stack"]),
            threads=[
                {k: x for k, x in t.items() if k != "link"}
                for t in p["threads"]
                if t["link"] == r["link"]
            ],
            versions=[
                {k: x for k, x in v.items() if k not in ("link", "sources")}
                for v in vs
                if v["link"] == r["link"]
            ],
        )
    return {
        **{k: v for k, v in p.items() if k not in ("keys", "owner", "review")},
        "state": calculate(d),
        "rows": lines(d),
        "status": status,
        "review": {k: r[k] for k in ("submitted", "expires", "stale", "ids")}
        if r
        else None,
    }


def invalidate(p):
    if p["versions"] and p["versions"][-1]["status"] == "Awaiting approvals":
        p["versions"][-1]["status"] = "Superseded"


def update(p, d):
    old = Draft(**p["draft"])
    if d.sources != old.sources:
        deny("The source is immutable.")
    for i in d.items:
        prev = next((j for j in old.items if j.id == i.id), None)
        if prev and (prev.title, prev.detail, prev.classification, prev.section) != (
            i.title,
            i.detail,
            i.classification,
            i.section,
        ):
            if prev.evidence:
                i.previous = prev.previous + [prev.evidence]
            i.evidence = None
            i.origin = "Developer entry"
            i.verification = "Human verified"
        elif i.evidence and (not prev or i.evidence != prev.evidence):
            deny("Invalid source.")
    for c in d.cards:
        if c not in old.cards:
            d.answers.pop(c.id, None)
        if c.id in d.answers:
            validate(c, d.answers[c.id])
    state = calculate(d)
    d.answers = {k: v for k, v in d.answers.items() if k in state["active"]}
    r = p["review"]
    if (
        r
        and not r["submitted"]
        and not r["stale"]
        and any(d.answers.get(k) != old.answers.get(k) for k in r["ids"])
        and d.cards == old.cards
    ):
        deny("Review in progress. Wait for submission or revoke the link.")
    if r and (
        any(c.id in r["ids"] and c not in d.cards for c in old.cards)
        or any(
            getattr(d, k) != getattr(old, k)
            for k in ("base", "currency", "budget", "agreed")
        )
    ):
        # Keep yesterday's snapshot intact and show only changes to previously shared terms.
        old_terms = Draft(**r["draft"])
        details = []

        def price(curr, n):
            return f"{curr} {n / 100:.2f}" if n is not None else "unpriced"

        for field in ("base", "budget"):
            before = price(old.currency, getattr(old, field))
            after = price(d.currency, getattr(d, field))
            if before != after:
                details.append(f"{field.title()}: {before} → {after}.")
        for c in old_terms.cards:
            other = next((j for j in d.cards if j.id == c.id), None)
            if other and other.price != c.price:
                details.append(
                    f"{c.question} {price(old.currency, c.price)} → {price(d.currency, other.price)}."
                )
        r["stale"] = (
            "Terms changed. "
            + " ".join(details)
            + " Ask for a new link to review current pricing and questions."
        )
        if not r["submitted"]:
            for k in r["ids"]:
                d.answers.pop(k, None)
    p["draft"] = d.model_dump()
    invalidate(p)


def select(d, ids):
    if not 1 <= len(set(ids)) <= 10:
        deny("Choose one to ten questions.", 422)
    cards = [c for c in d.cards if c.id in ids]
    if len(cards) != len(set(ids)):
        deny("Question unavailable.", 422)
    for c in cards:
        if c.kind in ("checkbox", "radio") and not c.options:
            deny("Add response options.", 422)
        c.item = ""
    d.answers = {k: v for k, v in d.answers.items() if k not in ids}
    carry = calculate(d)
    snap = Draft(
        title=d.title,
        cards=cards,
        budget=d.budget,
        base=carry["total"] if not carry["unknown"] else None,
        currency=d.currency,
    )
    calculate(snap)
    return snap


def validate(c, value):
    if value in ("Deferred", "Discuss"):
        return
    if (
        not value.strip()
        or len(value) > 2000
        or (c.kind == "binary" and value not in ("Include", "Exclude"))
    ):
        raise ValueError("Check your response.")
    if c.kind == "date":
        datetime.date.fromisoformat(value)
    if c.kind == "amount" and not re.fullmatch(r"\d{1,12}(\.\d{1,2})?", value):
        raise ValueError("Enter a positive amount.")
    if c.kind == "url" and not re.fullmatch(r"https?://[^\s]+", value):
        raise ValueError("Use a full website address.")
    if c.kind in ("checkbox", "radio") and any(
        x not in c.options
        for x in (value.split(" | ") if c.kind == "checkbox" else [value])
    ):
        raise ValueError("Choose a listed option.")


def respond(s, a):
    if a.id not in calculate(s)["active"]:
        deny("This decision is unavailable.")
    c = next(c for c in s.cards if c.id == a.id)
    validate(c, a.value)
    s.answers[a.id] = a.value
    active = calculate(s)["active"]
    s.answers = {k: v for k, v in s.answers.items() if k in active}


def mutate(db, p, op, a, public=False):
    actor = "Client link" if public else "Developer"
    d = Draft(**p["draft"])
    r = p["review"]
    vs = p["versions"]
    result = {}
    if public and op not in (
        "answer",
        "undo",
        "submit",
        "message",
        "acceptOutcome",
        "confirm",
        "request",
    ):
        deny()
    if op in ("requirements", "estimates", "edit"):
        if not a.draft:
            raise ValueError("Missing draft")
        if (
            op == "estimates"
            and a.draft.currency != d.currency
            and any(c.price is not None for c in d.cards)
        ):
            deny("Clear all extra amounts before changing currency.")
        if op == "estimates":
            for field in ("base", "agreed", "budget", "currency"):
                setattr(d, field, getattr(a.draft, field))
            update(p, d)
        else:
            update(p, a.draft)
    elif op == "archive":
        p["archived"] = not p["archived"]
    elif op in ("reviews", "revoke"):
        if r:
            db("delete from guests where link=?", r["link"])
            db("delete from links where id=?", r["link"])
            if not r["submitted"]:
                for k in r["ids"]:
                    d.answers.pop(k, None)
        invalidate(p)
        p["review"] = None
        if op == "reviews":
            snap = select(d.model_copy(deep=True), a.ids)
            for k in a.ids:
                d.answers.pop(k, None)
            token = secret()
            expires = int(time.time()) + 86400 * a.days
            db("insert into links values(?,?,?)", digest(token), p["id"], expires)
            p["review"] = dict(
                link=digest(token),
                ids=a.ids,
                draft=snap.model_dump(),
                stack=[],
                submitted=False,
                stale="",
                expires=expires,
            )
            result["token"] = token
        p["draft"] = d.model_dump()
    elif op in ("answer", "undo", "submit"):
        if not public or not r or r["submitted"] or r["stale"]:
            deny("This response set is closed.")
        s = Draft(**r["draft"])
        if op == "answer":
            r["stack"].append(s.answers.copy())
            respond(s, a)
        elif op == "undo":
            if not r["stack"]:
                deny("Nothing to undo.")
            s.answers = r["stack"].pop()
        else:
            if any(k not in s.answers for k in calculate(s)["active"]):
                deny("Answer the remaining questions first.")
            r["submitted"] = True
        for k in r["ids"]:
            d.answers.pop(k, None)
        d.answers.update(s.answers)
        r["draft"] = s.model_dump()
        p["draft"] = d.model_dump()
        invalidate(p)
    elif op in ("message", "meetings", "outcome", "request"):
        if not a.value.strip():
            raise ValueError("Enter a message.")
        if public and a.id and a.id not in r["ids"]:
            deny()
        if op == "request" and (
            not vs or vs[-1]["link"] != r["link"] or vs[-1]["number"] != a.version
        ):
            deny("Choose the current version.")
        if (
            op == "request"
            and vs
            and vs[-1]["link"] == r["link"]
            and vs[-1]["status"] == "Awaiting approvals"
        ):
            vs[-1]["status"] = "Changes requested"
        p["threads"].append(
            dict(
                id=uid(),
                anchor=a.id,
                kind=op,
                text=a.value,
                actor=actor,
                date=now(),
                link=r["link"] if r else "",
                confirmed=[actor],
            )
        )
    elif op == "acceptOutcome":
        t = next(
            t
            for t in p["threads"]
            if t["id"] == a.id
            and t["kind"] == "outcome"
            and (not public or t["link"] == r["link"])
        )
        if actor in t["confirmed"]:
            deny("Outcome already acknowledged.")
        t["confirmed"].append(actor)
        if len(t["confirmed"]) == 2:
            d.items.append(
                Item(
                    title=t["text"][:500],
                    detail=t["text"][500:],
                    origin="Meeting note",
                    verification="Human verified",
                    classification="Confirmed",
                )
            )
            p["draft"] = d.model_dump()
            invalidate(p)
    elif op == "versions":
        if not r or not r["submitted"] or r["stale"] or r["expires"] <= time.time():
            deny("A current submitted review is required.")
        state = calculate(d)
        if state["pending"] or state["conflicts"] or state["unknown"]:
            deny("Resolve open decisions, pricing and conflicts first.")
        invalidate(p)
        rows = lines(d)
        prior = next(
            (v["rows"] for v in reversed(vs) if v["status"] == "Confirmed"), {}
        )
        diff = {k: [] for k in ("Added", "Removed", "Modified", "Unchanged")}
        for k in dict.fromkeys([*rows, *prior]):
            kind = (
                "Added"
                if k not in prior
                else "Removed"
                if k not in rows
                else "Modified"
                if rows[k] != prior[k]
                else "Unchanged"
            )
            prefix = k + ": " if len(k) not in (32, 36) else ""
            diff[kind].append(
                prefix
                + (
                    prior[k] + " → " + rows[k]
                    if kind == "Modified"
                    else rows.get(k, prior.get(k))
                )
            )
        vs.append(
            dict(
                sources={i.id: i.evidence.model_dump() for i in d.items if i.evidence},
                number=len(vs) + 1,
                title=d.title,
                date=now(),
                status="Awaiting approvals",
                approvals={},
                rows=rows,
                diff=diff,
                link=r["link"],
            )
        )
    elif op == "confirm":
        if (
            not vs
            or vs[-1]["number"] != a.version
            or vs[-1]["status"] != "Awaiting approvals"
            or not r
            or vs[-1]["link"] != r["link"]
            or r["expires"] <= time.time()
        ):
            deny("This version is no longer open.")
        v = vs[-1]
        v["approvals"][actor] = now()
        if len(v["approvals"]) == 2:
            v["status"] = "Confirmed"
    elif op == "changes":
        baseline = next((v for v in reversed(vs) if v["status"] == "Confirmed"), None)
        if not baseline or not a.value.strip():
            deny("A confirmed baseline and a message are required.")
        src = Source(text=a.value, date=now())
        d.sources.append(src)
        terms = set(re.findall(r"\w+", subject(a.value))) - set(
            "a an i would you need to please add the we want for make it can and".split()
        )
        rows = baseline["rows"]
        matches = [
            (len(terms.intersection(re.findall(r"\w+", subject(v)))), k, v)
            for k, v in rows.items()
            if len(k) in (32, 36)
        ]
        score, k, prior = max(matches, default=(0, "", ""))
        original = baseline.get("sources", {}).get(k)
        kind = (
            "Unclear"
            if not terms or "?" in a.value
            else "New"
            if not score
            else "Previously excluded"
            if "· Excluded" in prior
            else "Already included"
            if terms.issubset(set(re.findall(r"\w+", subject(prior))))
            else "Modified"
        )
        p["changes"].append(
            dict(
                id=src.id,
                text=a.value,
                prior=original["quote"]
                if original and score
                else prior
                if score
                else "",
                kind=kind,
                baseline=baseline["number"],
                merged=False,
            )
        )
        p["draft"] = d.model_dump()
    elif op == "merge":
        change = next(x for x in p["changes"] if x["id"] == a.id and not x["merged"])
        t = change["text"]
        d.items.append(
            Item(
                title=t[:500],
                detail=t[500:],
                origin="Later clarification",
                evidence=Evidence(message=a.id, start=0, end=len(t), quote=t),
                verification="Source matched",
            )
        )
        change["merged"] = True
        p["draft"] = d.model_dump()
        invalidate(p)
    else:
        deny("Unknown action.", 404)
    p["rev"] += 1
    p["updated"] = now()
    p["keys"].append(a.key)
    p["history"].append(
        dict(
            actor=actor,
            date=now(),
            action=op,
            id=a.id,
            value=a.value,
            rev=p["rev"],
            estimate=calculate(Draft(**p["draft"]))["total"],
            currency=p["draft"]["currency"],
            version=a.version,
            question=next((c.question for c in d.cards if c.id == a.id), ""),
        )
    )
    return result
