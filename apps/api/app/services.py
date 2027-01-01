import datetime
import re
import time

from .budget import (
    build_conflicts,
    compute_budget_breakdown,
    compute_timeline,
)
from .domain import calculate, lines, now, subject
from .schemas import Card, Draft, Evidence, Item, Source, uid
from .storage import deny, digest, record_client_decision, secret

SCOPE_CLASSIFICATION_MAP = {
    "Already included": "Already included",
    "Previously excluded": "Previously excluded",
    "New": "New requirement",
    "Modified": "Modified requirement",
    "Unclear": "Clarification required",
}


def new(d, owner):
    prune_answers(d)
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
        meta=dict(requirements={}, estimates={}),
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
                if t["link"] == r["link"] and not t.get("internal_only", False)
            ],
            versions=[
                # Nested requirement records also contain private evidence and edit history.
                {k: v[k] for k in ("number", "title", "date", "status", "approvals", "rows", "diff")}
                for v in vs
                if v["link"] == r["link"]
            ],
        )
    return {
        **{
            k: v
            for k, v in p.items()
            if k not in ("keys", "owner", "review", "meta")
        },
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


def prune_answers(d):
    active = set(calculate(d)["active"])
    d.answers = {k: v for k, v in d.answers.items() if k in active}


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
            prev_c = next((oc for oc in old.cards if oc.id == c.id), None)
            if not prev_c or prev_c.model_copy(update={"selected": c.selected}) != c:
                d.answers.pop(c.id, None)
        if c.id in d.answers:
            validate(c, d.answers[c.id])
    prune_answers(d)
    r = p["review"]
    cards_unchanged = all(
        nc.model_copy(update={"selected": False}) == oc.model_copy(update={"selected": False})
        for nc, oc in zip(d.cards, old.cards)
    ) and len(d.cards) == len(old.cards)
    if (
        r
        and not r["submitted"]
        and not r["stale"]
        and any(d.answers.get(k) != old.answers.get(k) for k in r["ids"])
        and cards_unchanged
    ):
        deny("Review in progress. Wait for submission or revoke the link.")
    # The invitation includes a carried estimate from decisions outside the review.
    # Changes to that subtotal also invalidate the price the client saw.
    def carried(draft):
        copy = draft.model_copy(deep=True)
        for k in r["ids"]:
            copy.answers.pop(k, None)
        state = calculate(copy)
        return (state["total"], state["unknown"])

    if r and not r["stale"] and (
        any(c.id in r["ids"] and c not in d.cards for c in old.cards)
        or any(
            getattr(d, k) != getattr(old, k)
            for k in ("base", "currency", "budget", "agreed")
        )
        or (not r["submitted"] and carried(old) != carried(d))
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
    if not 1 <= len(set(ids)) <= 25:
        deny("Choose 1 to 25 questions.", 422)
    d = d.model_copy(deep=True)
    cards = [c for c in d.cards if c.id in ids]
    if len(cards) != len(set(ids)):
        deny("Question unavailable.", 422)
    for c in cards:
        if c.kind in ("checkbox", "radio") and (
            not c.options or len(set(c.options)) != len(c.options)
            or any(not option.strip() or " | " in option or option in ("Discuss", "Deferred") for option in c.options)
        ):
            deny("Use distinct, nonempty choices without the separator, Discuss or Deferred.", 422)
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
    prune_answers(s)


def _classify_scope_request(baseline: dict, text: str) -> tuple[str, str, str]:
    """Compare a subsequent client request against a confirmed brief version baseline.

    Returns (legacy_kind, canonical_classification, prior_reference).
    """
    stop_words = set(
        "a an i would you need to please add the we want for make it can and include also with this that our my".split()
    )
    raw_lower = text.strip().lower()
    terms = set(re.findall(r"\w+", subject(text))) - stop_words

    # Collect baseline entries from rows (deliverables, exclusions, items)
    rows = baseline.get("rows") or {}
    candidates = []
    for k, v in rows.items():
        if len(k) not in (32, 36):
            continue
        row_subject = subject(v)
        # Extract the text after '—' if present so section metadata tokens don't cause false matches
        after_dash = row_subject.split("—", 1)[-1] if "—" in row_subject else row_subject
        row_terms = set(re.findall(r"\w+", after_dash)) - stop_words
        overlap = len(terms.intersection(row_terms))
        if overlap:
            candidates.append((overlap, k, v, row_terms))

    best = max(candidates, key=lambda x: x[0], default=(0, "", "", set()))
    score, k, prior, prior_terms = best
    original = (baseline.get("sources") or {}).get(k)
    prior_ref = (
        original["quote"] if original and score else prior if score else ""
    )

    clarification_cue = bool(
        not terms
        or "?" in text
        or re.search(
            r"\b(clarify|unclear|not sure|confirm whether|could we maybe|depends|what about)\b",
            raw_lower,
        )
    )
    modify_cue = bool(
        re.search(
            r"\b(change|modify|update|upgrade|replace|instead of|expand|extend|switch)\b",
            raw_lower,
        )
    )

    if clarification_cue:
        kind = "Unclear"
    elif not score:
        kind = "New"
    elif "· Excluded" in prior:
        kind = "Previously excluded"
    elif modify_cue:
        kind = "Modified"
    elif terms.issubset(prior_terms):
        kind = "Already included"
    else:
        kind = "Modified"

    return kind, SCOPE_CLASSIFICATION_MAP[kind], prior_ref


def build_version_snapshot(p: dict, d: Draft, state: dict, vs: list[dict], link_hash: str) -> dict:
    """Create a complete immutable brief version snapshot preserving all scope & financial terms."""
    rows = lines(d)
    prior = next((v["rows"] for v in reversed(vs) if v["status"] == "Confirmed"), {})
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
    est_meta = (p.get("meta") or {}).get("estimates") or {}
    return dict(
        sources={i.id: i.evidence.model_dump() for i in d.items if i.evidence},
        number=len(vs) + 1,
        title=d.title,
        date=now(),
        status="Awaiting approvals",
        approvals={},
        rows=rows,
        diff=diff,
        link=link_hash,
        requirements=[i.model_dump() for i in d.items],
        deliverables=[
            i.model_dump()
            for i in d.items
            if i.classification == "Confirmed" and i.section == "Deliverables"
        ],
        exclusions=[
            i.model_dump() for i in d.items if i.classification == "Excluded"
        ],
        responsibilities=[
            i.model_dump() for i in d.items if i.section == "Responsibilities"
        ],
        budget=compute_budget_breakdown(d, state, est_meta),
        timeline=d.timeline or "To be confirmed",
        effort_summary=compute_timeline(d, state, est_meta),
        acceptance_criteria=d.acceptance or "To be confirmed",
    )


def create_review_session(
    db, p: dict, d: Draft, card_ids: list[str], expires_seconds: int, is_delta: bool = False
) -> str:
    """Create a fresh cryptographically random hashed-token review session."""
    r = p["review"]
    if r:
        db("delete from guests where link=?", r["link"])
        db("delete from links where id=?", r["link"])
        if not r["submitted"]:
            for k in r["ids"]:
                d.answers.pop(k, None)
    invalidate(p)
    snap = select(d, card_ids)
    for k in card_ids:
        d.answers.pop(k, None)
    prune_answers(d)
    token = secret()
    expires = int(time.time()) + expires_seconds
    db("insert into links(id, project, expires) values(?,?,?)", digest(token), p["id"], expires)
    p["review"] = dict(
        link=digest(token),
        ids=list(card_ids),
        draft=snap.model_dump(),
        stack=[],
        submitted=False,
        stale="",
        expires=expires,
        is_delta=is_delta,
    )
    p["draft"] = d.model_dump()
    return token


def create_delta_review_for_changes(
    db,
    p: dict,
    change_ids: list[str],
    days: int = 7,
    prices_minor: dict[str, int] | None = None,
    effort_days: dict[str, float] | None = None,
) -> tuple[str, list[str]]:
    """Create a focused review session containing ONLY changed scope decisions."""
    prices_minor = prices_minor or {}
    effort_days = effort_days or {}
    d = Draft(**p["draft"])
    card_ids: list[str] = []
    for cid in change_ids:
        ch = next((x for x in p["changes"] if x["id"] == cid), None)
        if not ch:
            deny(f"Scope change {cid} not found.", 404)
        linked_card_id = ch.get("card_id")
        existing_card = (
            next((c for c in d.cards if c.id == linked_card_id), None)
            if linked_card_id
            else None
        )
        if existing_card:
            if cid in prices_minor:
                existing_card.price = prices_minor[cid]
            if cid in effort_days:
                existing_card.days = effort_days[cid]
            card_ids.append(existing_card.id)
        else:
            classification = ch.get("classification") or SCOPE_CLASSIFICATION_MAP.get(
                ch.get("kind", "Unclear"), "Clarification required"
            )
            # Keep the original exclusion linked privately so an Include cannot
            # approve contradictory terms. The public snapshot strips item IDs.
            excluded = next((
                i.id for i in d.items if i.classification == "Excluded"
                and i.evidence and i.evidence.quote == ch.get("prior")
            ), "") if classification == "Previously excluded" else ""
            card = Card(
                item=excluded,
                question=f"Scope change ({classification}): {ch['text'][:500]}",
                reason=f"Compared against Version {ch['baseline']}. This decision does not change the approved version.",
                group="Scope change",
                kind="binary",
                price=prices_minor.get(cid),
                days=float(effort_days.get(cid, 0)),
            )
            d.cards.append(card)
            ch["card_id"] = card.id
            card_ids.append(card.id)

    token = create_review_session(db, p, d, card_ids, 86400 * days, is_delta=True)
    return token, card_ids


def export_brief(p: dict) -> dict:
    """Export a clean copyable brief without requiring a client review link."""
    d = Draft(**p["draft"])
    state = calculate(d)
    est_meta = (p.get("meta") or {}).get("estimates") or {}
    budget = compute_budget_breakdown(d, state, est_meta)
    timeline = compute_timeline(d, state, est_meta)
    vs = p.get("versions") or []
    latest_status = vs[-1]["status"] if vs else "Draft"
    heading = (
        f"Version {vs[-1]['number']} · {latest_status}"
        if vs and vs[-1]["rows"] == lines(d) and vs[-1]["title"] == d.title
        else f"Working draft · Revision {p['rev']}"
    )

    deliverables = [
        i
        for i in d.items
        if i.classification == "Confirmed"
        and i.section == "Deliverables"
        and not any(c.item == i.id and d.answers.get(c.id) == "Exclude" for c in d.cards)
        and not any(
            j.classification == "Excluded" and subject(j.title) == subject(i.title)
            for j in d.items
        )
    ]
    exclusions = [i for i in d.items if i.classification == "Excluded"]
    responsibilities = [i for i in d.items if i.section == "Responsibilities"]
    open_questions = [
        c.question for c in d.cards if c.id in state["pending"]
    ]

    checklist_lines = [
        f"- [{'x' if i.done else ' '}] {i.title} {i.detail}".strip()
        for i in deliverables
    ]
    for c in d.cards:
        if (
            c.id in state["active"]
            and c.kind == "binary"
            and d.answers.get(c.id) == "Include"
            and not any(i.id == c.item and i.classification == "Excluded" for i in d.items)
        ):
            suffix = "" if heading.endswith("· Confirmed") else " (pending joint approval)"
            checklist_lines.append(f"- [ ] {c.question}{suffix}")

    terms = lines(d)
    financial = "\n".join(f"- {k}: {terms[k]}" for k in ("Budget", "Base", "Estimate", "Amount for agreement"))
    md_parts = [
        f"# {d.title}",
        heading,
        f"Client: {d.client or 'To be confirmed'}",
        f"## Objective\n{d.overview or 'To be confirmed'}",
        "## Pricing\n" + financial,
        "## Conflicts\n" + ("\n".join(state["conflicts"]) or "None recorded."),
        "## Deliverables Checklist\n" + ("\n".join(checklist_lines) or "No confirmed deliverables yet."),
        "## Exclusions\n"
        + ("\n".join(f"- {i.title}" for i in exclusions) or "None recorded."),
        "## Responsibilities\n"
        + ("\n".join(f"- {i.title}" for i in responsibilities) or "To be confirmed."),
        f"## Timeline & Effort\nTarget timeline: {d.timeline or 'To be confirmed'}\nTotal effort: {timeline['total_person_days']:g} person-days (estimated elapsed: {timeline['estimated_elapsed_days']:g} days)",
        f"## Acceptance Criteria\n{d.acceptance or 'To be confirmed'}",
        "## Open Questions\n"
        + ("\n".join(f"- {q}" for q in open_questions) or "None recorded."),
    ]
    return dict(
        project_id=p["id"],
        title=d.title,
        status=heading,
        shared_with_client=bool(p.get("review")),
        checklist_text="\n".join(checklist_lines),
        open_questions_text="\n".join(f"• {q}" for q in open_questions),
        markdown="\n\n".join(md_parts),
        deliverables=[i.model_dump() for i in deliverables],
        exclusions=[i.model_dump() for i in exclusions],
        responsibilities=[i.model_dump() for i in responsibilities],
        budget=budget,
        timeline=timeline,
        conflicts=build_conflicts(d, state),
    )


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
        if op == "revoke":
            if r:
                db("delete from guests where link=?", r["link"])
                db("delete from links where id=?", r["link"])
                if not r["submitted"]:
                    for k in r["ids"]:
                        d.answers.pop(k, None)
            invalidate(p)
            p["review"] = None
            p["draft"] = d.model_dump()
        else:
            token = create_review_session(db, p, d, a.ids, 86400 * a.days)
            result["token"] = token
    elif op in ("answer", "undo", "submit"):
        if not public or not r or r["submitted"] or r["stale"]:
            deny("This response set is closed.")
        s = Draft(**r["draft"])
        if op == "answer":
            r["stack"].append(s.answers.copy())
            respond(s, a)
            record_client_decision(
                db, p["id"], r["link"], a.id, a.value, actor, a.key, is_undone=False
            )
        elif op == "undo":
            if not r["stack"]:
                deny("Nothing to undo.")
            prev_answers = r["stack"].pop()
            changed_keys = [
                k for k in set(s.answers) | set(prev_answers)
                if s.answers.get(k) != prev_answers.get(k)
            ]
            s.answers = prev_answers
            for ck in changed_keys:
                record_client_decision(
                    db,
                    p["id"],
                    r["link"],
                    ck,
                    prev_answers.get(ck, "Undone"),
                    actor,
                    f"{a.key}:{ck}" if len(changed_keys) > 1 else a.key,
                    is_undone=True,
                )
        else:
            if any(k not in s.answers for k in calculate(s)["active"]):
                deny("Answer the remaining questions first.")
            r["submitted"] = True
        for k in r["ids"]:
            d.answers.pop(k, None)
        d.answers.update(s.answers)
        prune_answers(d)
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
            (
                t
                for t in p["threads"]
                if t["id"] == a.id
                and t["kind"] == "outcome"
                and (not public or (r and t["link"] == r["link"]))
            ),
            None,
        )
        if not t:
            deny("Meeting outcome not found.", 404)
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
        critical = [c for c in build_conflicts(d, state) if c["severity"] == "critical"]
        if state["pending"] or state["conflicts"] or state["unknown"] or critical:
            deny("Resolve open decisions, pricing and conflicts first.", 409)
        invalidate(p)
        vs.append(build_version_snapshot(p, d, state, vs, r["link"]))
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
        if actor in v["approvals"]:
            deny("This party has already acknowledged the version.", 409)
        v["approvals"][actor] = now()
        if len(v["approvals"]) == 2:
            v["status"] = "Confirmed"
    elif op == "changes":
        baseline = next((v for v in reversed(vs) if v["status"] == "Confirmed"), None)
        if not baseline or not a.value.strip():
            deny("A confirmed baseline and a message are required.")
        src = Source(text=a.value, date=now())
        d.sources.append(src)
        kind, canonical_class, prior_ref = _classify_scope_request(baseline, a.value)
        p["changes"].append(
            dict(
                id=src.id,
                text=a.value,
                prior=prior_ref,
                kind=kind,
                classification=canonical_class,
                baseline=baseline["number"],
                merged=False,
                date=now(),
            )
        )
        p["draft"] = d.model_dump()
    elif op == "merge":
        change = next(
            (x for x in p["changes"] if x["id"] == a.id and not x["merged"]), None
        )
        if not change:
            deny("Scope change not found or already merged.", 404)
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
