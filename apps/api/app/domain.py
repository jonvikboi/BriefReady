import datetime
import re
from decimal import Decimal

from .knowledge import library
from .schemas import Card, Draft, Evidence, Item, Source


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def subject(s):
    return re.sub(r"\bapplication\b", "app", s.lower()).strip(" .?")


def analyse(a):
    s = a.text
    src = Source(text=s, date=now())
    d = Draft(
        sources=[src],
        title=a.title,
        client=a.client,
        mode="Manual" if a.manual else "Limited analysis",
    )
    if a.manual:
        return d
    if len(re.findall(r"\S+", s)) > 1800:
        d.warnings.append("Long input. Check for missed details.")

    def add(title, start, end, c="Confirmed", section="Deliverables"):
        if len(d.items) >= 350:
            if "Extraction limit reached." not in d.warnings:
                d.warnings.append("Extraction limit reached.")
            return
        d.items.append(
            Item(
                title=title[0].upper() + title[1:500],
                section=section,
                classification=c,
                verification="Source matched",
                origin="Original message",
                evidence=Evidence(
                    message=src.id, quote=s[start:end], start=start, end=end
                ),
            )
        )

    for m in re.finditer(r"[^!?\n.]+(?:[.](?=\s|$)|[!?])?|[.]\d+", s):
        clause = m[0].strip()
        if not clause:
            continue
        start = s.index(clause, m.start())
        end = start + len(clause)
        neg = re.search(
            r"\b(no|without|exclude|avoid|never|not|don['’]t|won['’]t|isn['’]t)\b",
            clause,
            re.I,
        )
        cond = re.search(
            r"\b(if|unless|maybe|might|could|possibly|optional|would|may|consider)\b|\?",
            clause,
            re.I,
        )
        matched = False
        for f in re.finditer(
            r"\b((?:clothing )?(?:e-commerce )?(?:website|site)|(?:online )?payments?|mobile app(?:lication)?|order tracking|shopping cart|checkout|login|dashboard|portfolio|booking system|chatbot|logo|landing page|product photos|modern|like Myntra|quickly|asap|soon|urgent)\b",
            clause,
            re.I,
        ):
            t = f[0]
            if re.match(
                r"(?i)^for (?:a |an |our |the )?[^,]+,", clause
            ) and f.start() < clause.index(","):
                continue
            vague = bool(
                re.fullmatch("modern|like Myntra|quickly|asap|soon|urgent", t, re.I)
            )
            excluded = neg and (
                neg.start() < f.start()
                or re.search("not (?:needed|required|wanted)", clause, re.I)
            )
            responsibility = re.search(
                r"\b(?:I|we) (?:will|can|shall) (?:provide|send|supply)", clause, re.I
            )
            c = "Unclear" if cond or vague else "Excluded" if excluded else "Confirmed"
            full = excluded or cond or responsibility
            add(
                clause if responsibility else t,
                start if full else start + f.start(),
                end if full else start + f.end(),
                c,
                "Context"
                if vague
                else "Responsibilities"
                if responsibility
                else "Deliverables",
            )
            matched = True
            if responsibility:
                break
        if not matched and not re.search(r"₹|\$|£|€|\b(?:INR|USD|GBP|EUR)\s*\d", clause, re.I):
            add(clause[:500], start, end, "Unclear", "Context")
    amounts = list(
        re.finditer(
            r"(₹|INR|\$|USD|EUR|€|£|GBP)\s*([\d,]+(?:\.\d{1,2})?)\s*(k\b)?", s, re.I
        )
    )
    for m in amounts:
        code = m[1].upper()
        context = (
            re.split(r"[.!?\n]", s[:m.start()])[-1]
            + m[0]
            + re.split(r"[.!?\n]", s[m.end():])[0]
        )
        if (
            len(amounts) == 1
            and re.search(r"\bbudget\b", context, re.I)
            and not re.search(r"\b(if|maybe|might|not|without|unless|could)\b", context, re.I)
            and len(m[2]) < 15
            and re.fullmatch(
                r"(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d{1,2})?",
                m[2].removesuffix(","),
            )
            and not re.match(r"[.\d]\d|[a-zA-Z]", s[m.end():])
        ):
            n = int(Decimal(m[2].replace(",", "")) * (100000 if m[3] else 100))
            if n <= 10**14:
                d.currency = {"₹": "INR", "$": "USD", "£": "GBP", "€": "EUR"}.get(
                    code, code
                )
                d.budget = n
        add(
            m[0].strip(),
            m.start(),
            m.start() + len(m[0].strip()),
            "Confirmed" if d.budget != None else "Unclear",
            "Budget",
        )
    for pat, q, r, weights in sorted(
        library,
        key=lambda e: -sum(x * y for x, y in zip(e[3], [0.3, 0.25, 0.2, 0.15, 0.1])),
    ):
        if re.search(pat, s, re.I) and not (
            pat == "mobile app"
            and any(
                subject(i.title) == "mobile app" and i.classification == "Excluded"
                for i in d.items
            )
        ):
            hit = next(
                (i for i in d.items if re.search(pat, i.title, re.I) and pat != "."),
                None,
            )
            if "shop live" in q and not re.search("shop|commerce", s, re.I):
                q = q.replace("shop", "project")
            d.cards.append(Card(question=q, reason=r, item=hit.id if hit else ""))
    for i in d.items:
        if i.classification == "Unclear" and not any(c.item == i.id for c in d.cards):
            d.cards.append(
                Card(
                    item=i.id,
                    question=f"What do you mean by “{i.title}”?",
                    reason="The request needs clarification.",
                )
            )
    return d


OPEN = ("", "Discuss", "Deferred")


def calculate(d):
    cards = {c.id: c for c in d.cards}
    if set(cards).intersection(i.id for i in d.items):
        raise ValueError("Conflicting ids.")
    if len(cards) != len(d.cards) or len({i.id for i in d.items}) != len(d.items):
        raise ValueError("Duplicate identifiers.")
    conflicts = []
    for i in d.items:
        if i.classification == "Excluded" and any(
            j.classification == "Confirmed" and subject(j.title) == subject(i.title)
            for j in d.items
        ):
            conflicts.append(
                f"Both requested and excluded: {i.title}. Check both sources."
            )
    active = []
    for c in d.cards:
        seen = {c.id}
        p = c
        visible = True
        while p.parent:
            if p.parent not in cards or p.parent in seen:
                raise ValueError(
                    "Missing dependency or circular question. Check your selection."
                )
            if cards[p.parent].kind != "binary":
                raise ValueError("A dependency needs a yes/no parent question.")
            seen.add(p.parent)
            if (
                p.relation in ("Follow-up", "Prerequisite")
                and d.answers.get(p.parent) != "Include"
            ):
                visible = False
            p = cards[p.parent]
        if visible:
            active.append(c.id)
    total = d.base
    days = 0
    unknown = []
    options = {}
    for c in d.cards:
        if c.id not in active:
            continue
        linked = next((i for i in d.items if i.id == c.item), None)
        if (
            linked
            and c.kind == "binary"
            and d.answers.get(c.id) == "Include"
            and linked.classification == "Excluded"
        ):
            conflicts.append("Included proposal contradicts exclusion: " + linked.title)
        a = d.answers.get(c.id)
        conflict = (
            c.parent
            and c.relation in ("Alternative", "Incompatible")
            and d.answers.get(c.parent) == "Include"
            and c.parent in active
        )
        if conflict and a == "Include":
            conflicts.append(
                "Choose only one: " + cards[c.parent].question + " / " + c.question
            )
        if c.kind == "binary" and a == "Include":
            days += c.days
            if c.included:
                continue
            if c.price is None:
                unknown.append(c.question)
            elif total is not None:
                total += c.price
        if conflict:
            options[c.id] = cards[c.parent].question
        if (
            c.parent
            and c.relation in ("Alternative", "Incompatible")
            and a == "Include"
        ):
            options[c.parent] = c.question
    over = max(0, total - d.budget) if d.budget is not None and total != None else 0
    if over and d.agreed != total:
        conflicts.append(
            "Estimate exceeds the stated budget. Discuss a revised amount or remove extras."
        )
    if d.agreed != None and total != None and d.agreed != total:
        conflicts.append("Proposed agreement differs from the current estimate.")
    pending = [k for k in active if d.answers.get(k, "") in OPEN]
    return dict(
        active=active,
        pending=pending,
        total=total,
        days=days,
        unknown=unknown,
        over=over,
        conflicts=conflicts,
        options=options,
    )


def lines(d):
    state = calculate(d)
    rows = {
        "Objective": d.overview or "To be confirmed",
        "Timeline": d.timeline or "To be confirmed",
        "Acceptance criteria": d.acceptance or "To be confirmed",
    }
    for i in d.items:
        rows[i.id] = (
            f"{i.section} · {i.classification} · {i.origin} · {i.verification} — {i.title} {i.detail}".strip()
        )
    for c in d.cards:
        if c.id in state["active"]:
            cost = (
                (
                    "included in base"
                    if c.included
                    else f"{d.currency} {c.price / 100:.2f}"
                    if c.price != None
                    else "unpriced"
                )
                + f", {c.days:g} person-days"
                if c.kind == "binary"
                else ""
            )
            rows[c.id] = (
                f"{c.group} · {c.question} {c.reason} {cost} — {d.answers.get(c.id, 'To be confirmed')}"
            )
    for k, v in [
        ("Budget", d.budget),
        ("Base", d.base),
        ("Estimate", state["total"]),
        ("Amount for agreement", d.agreed),
    ]:
        rows[k] = f"{d.currency} {v / 100:.2f}" if v != None else "To be confirmed"
    if state["unknown"]:
        rows["Estimate"] += " (incomplete, unpriced extras: " + ", ".join(state["unknown"]) + ")"
    return rows
