"""Requirement-anchored discussions, meeting proposals, auto-agendas, and provisional outcomes."""

import json
from datetime import datetime, timezone
from uuid import uuid4

from .budget import build_conflicts
from .domain import calculate
from .schemas import Draft, Item
from .storage import deny, is_postgres


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_json(val, default):
    if val is None:
        return default
    if isinstance(val, (list, dict)):
        return val
    try:
        return json.loads(val)
    except Exception:
        return default


def list_discussions(
    db,
    project_id: str,
    status: str | None = None,
    requirement_id: str | None = None,
    public_only: bool = False,
    review_link_hash: str | None = None,
) -> list[dict]:
    pg = is_postgres()
    clauses = ["d.project_id = ?"]
    params: list = [project_id]
    if status in ("open", "resolved"):
        clauses.append("d.status = ?")
        params.append(status)
    if requirement_id:
        clauses.append("d.anchor_key = ?")
        params.append(requirement_id)
    if public_only:
        clauses.append("d.internal_only = ?")
        params.append(False if pg else 0)
        if review_link_hash:
            clauses.append(
                "(d.review_session_id is null or d.review_session_id in (select id from review_sessions where token_hash=?))"
            )
            params.append(review_link_hash)

    rows = db(
        f"select d.id, d.project_id, d.anchor_key, d.title, d.internal_only, d.status, d.resolved_by, d.resolved_at, d.created_by, d.created_at, d.updated_at "
        f"from discussions d where {' and '.join(clauses)} order by d.created_at desc",
        *params,
    ).fetchall()

    result = []
    for r in rows:
        did = str(r[0])
        msgs = db(
            "select id, kind, body, actor, confirmed_actors, created_at from discussion_messages where discussion_id=? order by created_at asc",
            did,
        ).fetchall()
        result.append(
            dict(
                id=did,
                project_id=r[1],
                requirement_id=r[2] or "",
                title=r[3] or "",
                internal_only=bool(r[4]),
                status=r[5],
                resolved_by=r[6],
                resolved_at=str(r[7]) if r[7] else None,
                created_by=r[8],
                created_at=str(r[9]),
                updated_at=str(r[10]),
                messages=[
                    dict(
                        id=str(m[0]),
                        kind=m[1],
                        body=m[2],
                        actor=m[3],
                        confirmed_actors=_parse_json(m[4], []),
                        created_at=str(m[5]),
                    )
                    for m in msgs
                ],
            )
        )
    return result


def create_discussion_thread(
    db,
    p: dict,
    actor: str,
    message: str,
    requirement_id: str = "",
    title: str = "",
    internal_only: bool = False,
) -> dict:
    pg = is_postgres()
    pid = p["id"]
    now_iso = _now_iso()
    did = str(uuid4())
    req_uuid = None
    if requirement_id:
        rrow = db(
            "select id from requirements where project_id=? and item_key=?",
            pid,
            requirement_id,
        ).fetchone()
        if rrow:
            req_uuid = str(rrow[0])

    rs_uuid = None
    if not internal_only and p.get("review"):
        rsrow = db(
            "select id from review_sessions where token_hash=?",
            p["review"]["link"],
        ).fetchone()
        if rsrow:
            rs_uuid = str(rsrow[0])

    resolved_title = title.strip()
    if not resolved_title and requirement_id:
        draft = p.get("draft") or {}
        hit = next(
            (i["title"] for i in draft.get("items") or [] if i["id"] == requirement_id),
            None,
        ) or next(
            (c["question"] for c in draft.get("cards") or [] if c["id"] == requirement_id),
            None,
        )
        resolved_title = hit or "Requirement discussion"
    if not resolved_title:
        resolved_title = "General scope discussion"

    db(
        "insert into discussions(id, project_id, requirement_id, review_session_id, anchor_key, title, internal_only, status, created_by, created_at, updated_at) "
        "values(?,?,?,?,?,?,?,?,?,?,?)",
        did,
        pid,
        req_uuid,
        rs_uuid,
        requirement_id,
        resolved_title[:300],
        internal_only if pg else int(internal_only),
        "open",
        actor,
        now_iso,
        now_iso,
    )
    mid = str(uuid4())
    db(
        "insert into discussion_messages(id, discussion_id, project_id, kind, body, actor, confirmed_actors, created_at) "
        "values(?,?,?,?,?,?,?,?)",
        mid,
        did,
        pid,
        "message",
        message.strip(),
        actor,
        json.dumps([actor]),
        now_iso,
    )
    return list_discussions(db, pid, requirement_id=None)[0]


def append_discussion_message(
    db,
    project_id: str,
    discussion_id: str,
    actor: str,
    message: str,
    public_only: bool = False,
) -> dict:
    row = db(
        "select id, internal_only, status from discussions where id=? and project_id=?",
        discussion_id,
        project_id,
    ).fetchone()
    if not row:
        deny("Discussion thread not found.", 404)
    if public_only and bool(row[1]):
        deny("Discussion thread not accessible.", 403)
    now_iso = _now_iso()
    db(
        "insert into discussion_messages(id, discussion_id, project_id, kind, body, actor, confirmed_actors, created_at) "
        "values(?,?,?,?,?,?,?,?)",
        str(uuid4()),
        discussion_id,
        project_id,
        "message",
        message.strip(),
        actor,
        json.dumps([actor]),
        now_iso,
    )
    db(
        "update discussions set updated_at=? where id=?",
        now_iso,
        discussion_id,
    )
    threads = [t for t in list_discussions(db, project_id) if t["id"] == discussion_id]
    return threads[0]


def resolve_discussion_thread(
    db,
    project_id: str,
    discussion_id: str,
    actor: str,
    resolved: bool = True,
) -> dict:
    row = db(
        "select id from discussions where id=? and project_id=?",
        discussion_id,
        project_id,
    ).fetchone()
    if not row:
        deny("Discussion thread not found.", 404)
    now_iso = _now_iso()
    new_status = "resolved" if resolved else "open"
    db(
        "update discussions set status=?, resolved_by=?, resolved_at=?, updated_at=? where id=?",
        new_status,
        actor if resolved else None,
        now_iso if resolved else None,
        now_iso,
        discussion_id,
    )
    threads = [t for t in list_discussions(db, project_id) if t["id"] == discussion_id]
    return threads[0]


def generate_meeting_agenda(db, p: dict) -> list[dict]:
    """Generate a structured meeting agenda from unresolved requirements, decisions, conflicts, and discussions."""
    draft = Draft(**p["draft"])
    state = calculate(draft)
    conflicts = build_conflicts(draft, state)
    agenda: list[dict] = []

    for cf in conflicts:
        agenda.append(
            dict(
                category="Conflict",
                priority="high",
                topic=cf["message"],
                reference_ids=cf["affected_keys"],
            )
        )

    for item in draft.items:
        if item.classification in ("Unclear", "Missing"):
            agenda.append(
                dict(
                    category="Unresolved requirement",
                    priority="medium",
                    topic=f"{item.title} ({item.classification})",
                    reference_ids=[item.id],
                )
            )

    pending_set = set(state["pending"])
    for card in draft.cards:
        if card.id in pending_set:
            ans = draft.answers.get(card.id) or "Unanswered"
            agenda.append(
                dict(
                    category="Open decision",
                    priority="high" if ans == "Discuss" else "medium",
                    topic=f"{card.question} [{ans}]",
                    reference_ids=[card.id],
                )
            )

    open_threads = list_discussions(db, p["id"], status="open")
    for th in open_threads:
        if not th["internal_only"]:
            agenda.append(
                dict(
                    category="Open discussion",
                    priority="medium",
                    topic=th["title"],
                    reference_ids=[th["id"]],
                )
            )

    return agenda


def list_meeting_proposals(db, project_id: str, public_only: bool = False, review_link_hash: str | None = None) -> list[dict]:
    clauses = ["project_id = ?"]
    params: list = [project_id]
    if public_only and review_link_hash:
        clauses.append(
            "(review_session_id is null or review_session_id in (select id from review_sessions where token_hash=?))"
        )
        params.append(review_link_hash)

    rows = db(
        f"select id, project_id, discussion_id, title, proposed_slots, timezone, agenda, status, provisional_outcome, outcome_confirmed_by, outcome_status, created_by, created_at, updated_at "
        f"from meeting_proposals where {' and '.join(clauses)} order by created_at desc",
        *params,
    ).fetchall()
    return [
        dict(
            id=str(r[0]),
            project_id=r[1],
            discussion_id=str(r[2]) if r[2] else "",
            title=r[3],
            proposed_slots=_parse_json(r[4], []),
            timezone=r[5],
            agenda=_parse_json(r[6], []),
            status=r[7],
            provisional_outcome=r[8],
            outcome_confirmed_by=_parse_json(r[9], []),
            outcome_status=r[10],
            created_by=r[11],
            created_at=str(r[12]),
            updated_at=str(r[13]),
        )
        for r in rows
    ]


def create_meeting_proposal(
    db,
    p: dict,
    actor: str,
    title: str,
    proposed_slots: list[dict],
    tz: str,
    discussion_id: str = "",
    include_auto_agenda: bool = True,
    extra_agenda_items: list[str] | None = None,
) -> dict:
    pid = p["id"]
    now_iso = _now_iso()
    mid = str(uuid4())
    agenda = generate_meeting_agenda(db, p) if include_auto_agenda else []
    for extra in extra_agenda_items or []:
        if extra.strip():
            agenda.append(
                dict(
                    category="Custom",
                    priority="medium",
                    topic=extra.strip(),
                    reference_ids=[],
                )
            )
    rs_uuid = None
    if p.get("review"):
        rsrow = db(
            "select id from review_sessions where token_hash=?",
            p["review"]["link"],
        ).fetchone()
        if rsrow:
            rs_uuid = str(rsrow[0])

    valid_disc = None
    if discussion_id:
        drow = db(
            "select id from discussions where id=? and project_id=?",
            discussion_id,
            pid,
        ).fetchone()
        if drow:
            valid_disc = str(drow[0])

    db(
        "insert into meeting_proposals(id, project_id, discussion_id, review_session_id, title, proposed_slots, timezone, agenda, status, provisional_outcome, outcome_confirmed_by, outcome_status, created_by, created_at, updated_at) "
        "values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        mid,
        pid,
        valid_disc,
        rs_uuid,
        title.strip(),
        json.dumps(proposed_slots),
        tz.strip(),
        json.dumps(agenda),
        "proposed",
        None,
        json.dumps([]),
        "none",
        actor,
        now_iso,
        now_iso,
    )
    return [m for m in list_meeting_proposals(db, pid) if m["id"] == mid][0]


def record_provisional_meeting_outcome(
    db, project_id: str, meeting_id: str, actor: str, outcome: str
) -> dict:
    row = db(
        "select id, outcome_status from meeting_proposals where id=? and project_id=?",
        meeting_id,
        project_id,
    ).fetchone()
    if not row:
        deny("Meeting proposal not found.", 404)
    if row[1] == "confirmed":
        deny("Meeting outcome is already confirmed and locked.", 409)
    now_iso = _now_iso()
    db(
        "update meeting_proposals set provisional_outcome=?, outcome_confirmed_by=?, outcome_status='provisional', status='completed', updated_at=? where id=?",
        outcome.strip(),
        json.dumps([actor]),
        now_iso,
        meeting_id,
    )
    return [m for m in list_meeting_proposals(db, project_id) if m["id"] == meeting_id][0]


def confirm_meeting_outcome(
    db, p: dict, meeting_id: str, actor: str
) -> tuple[dict, bool]:
    """Confirm a provisional meeting outcome. Returns (meeting_dict, newly_confirmed_by_both)."""
    pid = p["id"]
    row = db(
        "select id, provisional_outcome, outcome_confirmed_by, outcome_status from meeting_proposals where id=? and project_id=?",
        meeting_id,
        pid,
    ).fetchone()
    if not row:
        deny("Meeting proposal not found.", 404)
    if not row[1]:
        deny("No provisional meeting outcome recorded yet.", 409)
    if row[3] == "confirmed":
        deny("Meeting outcome already confirmed.", 409)
    confirmed_by = _parse_json(row[2], [])
    if actor in confirmed_by:
        deny("You have already confirmed this meeting outcome.", 409)
    confirmed_by.append(actor)
    both_confirmed = len(set(confirmed_by)) >= 2
    new_outcome_status = "confirmed" if both_confirmed else "provisional"
    now_iso = _now_iso()
    db(
        "update meeting_proposals set outcome_confirmed_by=?, outcome_status=?, updated_at=? where id=?",
        json.dumps(confirmed_by),
        new_outcome_status,
        now_iso,
        meeting_id,
    )
    if both_confirmed:
        d = Draft(**p["draft"])
        text = row[1]
        d.items.append(
            Item(
                title=text[:500],
                detail=text[500:],
                origin="Meeting note",
                verification="Human verified",
                classification="Confirmed",
            )
        )
        p["draft"] = d.model_dump()
        if p["versions"] and p["versions"][-1]["status"] == "Awaiting approvals":
            p["versions"][-1]["status"] = "Superseded"
    updated = [m for m in list_meeting_proposals(db, pid) if m["id"] == meeting_id][0]
    return updated, both_confirmed
