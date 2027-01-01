"""Deterministic budget, parallel-aware effort, conflict, readiness, and dashboard engine."""

from collections import deque

from .domain import calculate, subject
from .schemas import Draft


def compute_timeline(draft: Draft, state: dict, est_meta: dict | None = None) -> dict:
    """Compute both additive effort person-days and parallel-track critical path elapsed days."""
    est_meta = est_meta or {}
    active_set = set(state["active"])
    included_cards = [
        c
        for c in draft.cards
        if c.id in active_set
        and c.kind == "binary"
        and draft.answers.get(c.id) == "Include"
    ]
    total_person_days = round(sum(float(c.days) for c in included_cards), 2)
    if not included_cards:
        return dict(
            total_person_days=0.0,
            estimated_elapsed_days=0.0,
            parallel_tracks={},
            target_timeline=draft.timeline or "To be confirmed",
            schedule_note="No included effort items selected yet.",
        )

    by_id = {c.id: c for c in included_cards}
    indegree = {c.id: 0 for c in included_cards}
    children: dict[str, list[str]] = {c.id: [] for c in included_cards}
    for c in included_cards:
        if (
            c.parent
            and c.parent in by_id
            and c.relation in ("Prerequisite", "Follow-up")
        ):
            children[c.parent].append(c.id)
            indegree[c.id] += 1

    queue = deque([cid for cid, deg in indegree.items() if deg == 0])
    topo: list[str] = []
    while queue:
        cid = queue.popleft()
        topo.append(cid)
        for nxt in children[cid]:
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                queue.append(nxt)
    # Fallback safeguard if any remaining nodes
    for c in included_cards:
        if c.id not in topo:
            topo.append(c.id)

    track_free_at: dict[str, float] = {}
    card_finish: dict[str, float] = {}
    for cid in topo:
        c = by_id[cid]
        track = str((est_meta.get(cid) or {}).get("parallel_track") or "main")
        dep_ready = 0.0
        if (
            c.parent
            and c.parent in card_finish
            and c.relation in ("Prerequisite", "Follow-up")
        ):
            dep_ready = card_finish[c.parent]
        start = max(dep_ready, track_free_at.get(track, 0.0))
        finish = round(start + float(c.days), 2)
        track_free_at[track] = finish
        card_finish[cid] = finish

    elapsed = round(max(card_finish.values(), default=0.0), 2)
    track_summary = {k: round(v, 2) for k, v in sorted(track_free_at.items())}
    note = (
        f"Parallel execution across {len(track_summary)} tracks reduces elapsed work from "
        f"{total_person_days:g} person-days to {elapsed:g} elapsed days."
        if len(track_summary) > 1 and elapsed < total_person_days
        else "Sequential effort on a single track; calendar dates must be confirmed manually."
    )
    return dict(
        total_person_days=total_person_days,
        estimated_elapsed_days=elapsed,
        parallel_tracks=track_summary,
        target_timeline=draft.timeline or "To be confirmed",
        schedule_note=note,
    )


def compute_budget_breakdown(
    draft: Draft, state: dict, est_meta: dict | None = None
) -> dict:
    """Deterministic integer minor-unit financial breakdown (zero floating-point money)."""
    est_meta = est_meta or {}
    active_set = set(state["active"])

    included_in_base = []
    selected_optional = []
    rejected_optional = []
    pending_optional = []
    extras_minor = 0

    for c in draft.cards:
        if c.id not in active_set or c.kind != "binary":
            continue
        em = est_meta.get(c.id) or {}
        ans = draft.answers.get(c.id, "")
        entry = dict(
            card_id=c.id,
            question=c.question,
            group=c.group,
            additional_cost_minor=0 if c.included else c.price,
            effort_person_days=float(c.days),
            parallel_track=str(em.get("parallel_track", "main")),
            included_in_base=c.included,
            priority=int(em.get("priority", 3)),
            mandatory=bool(em.get("mandatory", False)),
            decision=ans or "Pending",
        )
        if c.included:
            included_in_base.append(entry)
            if ans == "Exclude":
                rejected_optional.append(entry)
            elif ans != "Include":
                pending_optional.append(entry)
        elif ans == "Include":
            selected_optional.append(entry)
            if c.price is not None:
                extras_minor += c.price
        elif ans == "Exclude":
            rejected_optional.append(entry)
        else:
            pending_optional.append(entry)

    revised = state["total"]
    budget_diff = (
        revised - draft.budget
        if revised is not None and draft.budget is not None
        else None
    )
    overrun = state["over"]
    within_budget = (
        revised <= draft.budget
        if revised is not None and draft.budget is not None
        else None
    )
    estimate_complete = revised is not None and len(state["unknown"]) == 0
    if not estimate_complete and within_budget:
        # A partial sum can prove an overrun, but cannot prove affordability.
        within_budget = None
        budget_diff = None
    price_agreement_required = bool(
        overrun > 0
        or (revised is not None and draft.agreed != revised)
        or not estimate_complete
    )

    return dict(
        currency=draft.currency,
        stated_budget_minor=draft.budget,
        base_cost_minor=draft.base,
        extras_cost_minor=extras_minor,
        revised_estimate_minor=revised,
        agreed_amount_minor=draft.agreed,
        budget_difference_minor=budget_diff,
        budget_overrun_minor=overrun,
        within_budget=within_budget,
        estimate_complete=estimate_complete,
        price_agreement_required=price_agreement_required,
        included_in_base_features=included_in_base,
        selected_optional_features=selected_optional,
        rejected_optional_features=rejected_optional,
        pending_optional_features=pending_optional,
        unpriced_selected_features=list(state["unknown"]),
    )


def build_conflicts(draft: Draft, state: dict) -> list[dict]:
    """Build structured conflict details with severity and actionable resolution options."""
    cards = {c.id: c for c in draft.cards}
    active_set = set(state["active"])
    conflicts: list[dict] = []

    # 1. Contradictory requirements (Confirmed + Excluded for same subject)
    for i in draft.items:
        if i.classification == "Excluded":
            matching = [
                j
                for j in draft.items
                if j.classification == "Confirmed"
                and subject(j.title) == subject(i.title)
            ]
            if matching:
                conflicts.append(
                    dict(
                        severity="critical",
                        conflict_type="scope_contradiction",
                        message=f"Both requested and excluded: {i.title}. Check both sources.",
                        affected_keys=[i.id, *[m.id for m in matching]],
                        options=[
                            "Confirm exclusion and remove conflicting deliverable",
                            "Clarify with client and update classification",
                        ],
                    )
                )

    # 2. Included proposal contradicts exclusion
    for c in draft.cards:
        if c.id not in active_set:
            continue
        linked = next((i for i in draft.items if i.id == c.item), None)
        if (
            linked
            and c.kind == "binary"
            and draft.answers.get(c.id) == "Include"
            and linked.classification == "Excluded"
        ):
            conflicts.append(
                dict(
                    severity="critical",
                    conflict_type="exclusion_contradiction",
                    message="Included proposal contradicts exclusion: " + linked.title,
                    affected_keys=[c.id, linked.id],
                    options=[
                        "Exclude the conflicting proposal",
                        "Reclassify the earlier exclusion after explicit confirmation",
                    ],
                )
            )

    # 3. Incompatible / alternative pairs both included
    for c in draft.cards:
        if c.id not in active_set:
            continue
        if (
            c.parent
            and c.parent in cards
            and c.parent in active_set
            and c.relation in ("Alternative", "Incompatible")
            and draft.answers.get(c.parent) == "Include"
            and draft.answers.get(c.id) == "Include"
        ):
            conflicts.append(
                dict(
                    severity="critical",
                    conflict_type="incompatible_features",
                    message="Choose only one: "
                    + cards[c.parent].question
                    + " / "
                    + c.question,
                    affected_keys=[c.parent, c.id],
                    options=[
                        f"Exclude {cards[c.parent].question}",
                        f"Exclude {c.question}",
                    ],
                )
            )

    # 4. Budget overrun without agreed revision
    if state["over"] and draft.agreed != state["total"]:
        conflicts.append(
            dict(
                severity="critical",
                conflict_type="budget_overrun",
                message="Estimate exceeds the stated budget. Discuss a revised amount or remove extras.",
                affected_keys=[],
                options=[
                    "Exclude optional extras to stay within budget",
                    "Confirm a revised agreed amount with the client",
                    "Run budget optimization recommendations",
                ],
            )
        )

    # 5. Agreed amount differs from revised estimate
    if (
        draft.agreed is not None
        and state["total"] is not None
        and draft.agreed != state["total"]
    ):
        conflicts.append(
            dict(
                severity="critical",
                conflict_type="agreement_mismatch",
                message="Proposed agreement differs from the current estimate.",
                affected_keys=[],
                options=[
                    "Update the proposed agreement amount to match the current estimate",
                    "Adjust selected features to match the agreed amount",
                ],
            )
        )

    # 6. Unpriced included features
    for title in state["unknown"]:
        conflicts.append(
            dict(
                severity="critical",
                conflict_type="unpriced_feature",
                message=f"Selected feature is unpriced: {title}",
                affected_keys=[],
                options=["Enter an explicit price or mark as included in base"],
            )
        )

    return conflicts


def compute_readiness(draft: Draft, state: dict, conflicts: list[dict]) -> dict:
    """Compute transparent readiness ratio. Readiness never grants approval automatically."""
    total = len(state["active"])
    pending = len(state["pending"])
    resolved = total - pending
    pct = round((resolved / total) * 100.0, 1) if total > 0 else 0.0
    label = (
        f"{resolved} of {total} decisions resolved" if total > 0 else "Review needed"
    )
    blocking: list[str] = []
    if pending > 0:
        blocking.append(f"{pending} applicable decision(s) remain unresolved.")
    for cf in conflicts:
        if cf["severity"] == "critical":
            blocking.append(cf["message"])
    if draft.base is None and any(
        c.kind == "binary" and draft.answers.get(c.id) == "Include"
        for c in draft.cards
        if c.id in state["active"]
    ):
        blocking.append("Base estimate is not set.")
    return dict(
        resolved_applicable=resolved,
        total_applicable=total,
        percentage=pct,
        label=label,
        ready_for_approval=len(blocking) == 0 and total > 0,
        blocking_reasons=blocking,
    )


def build_dashboard_summary(p: dict, open_discussions: list[dict] | None = None) -> dict:
    """Build the authoritative developer dashboard summary directly from persisted project state."""
    draft = Draft(**p["draft"])
    state = calculate(draft)
    est_meta = (p.get("meta") or {}).get("estimates") or {}
    budget = compute_budget_breakdown(draft, state, est_meta)
    timeline = compute_timeline(draft, state, est_meta)
    conflicts = build_conflicts(draft, state)
    readiness = compute_readiness(draft, state, conflicts)

    review = p.get("review")
    review_active = bool(review)
    review_submitted = bool(review and review.get("submitted"))
    if review:
        snap = Draft(**review["draft"])
        snap_state = calculate(snap)
        snap_active_set = set(snap_state["active"])
        snap_total = len(snap_state["active"])
        snap_answered = sum(
            1
            for cid in snap_state["active"]
            if snap.answers.get(cid, "") not in ("", "Deferred", "Discuss")
        )
        completion_pct = (
            round((snap_answered / snap_total) * 100.0, 1) if snap_total > 0 else 100.0
        )
        total_features = snap_total
        accepted_count = sum(
            1
            for cid in snap_state["active"]
            if snap.answers.get(cid) == "Include"
            or (
                next((c.kind for c in snap.cards if c.id == cid), "binary") != "binary"
                and snap.answers.get(cid, "") not in ("", "Deferred", "Discuss", "Exclude")
            )
        )
        rejected_count = sum(
            1 for cid in snap_state["active"] if snap.answers.get(cid) == "Exclude"
        )
        deferred_count = sum(
            1 for cid in snap_state["active"] if snap.answers.get(cid) == "Deferred"
        )
        discuss_count = sum(
            1 for cid in snap_state["active"] if snap.answers.get(cid) == "Discuss"
        )
        pending_count = len(snap_state["pending"])
        review_expires_at = int(review.get("expires") or 0) or None
    else:
        completion_pct = readiness["percentage"]
        binary_active = [c for c in draft.cards if c.id in state["active"] and c.kind == "binary"]
        total_features = len(binary_active)
        accepted_count = sum(1 for c in binary_active if draft.answers.get(c.id) == "Include")
        rejected_count = sum(1 for c in binary_active if draft.answers.get(c.id) == "Exclude")
        deferred_count = sum(1 for c in binary_active if draft.answers.get(c.id) == "Deferred")
        discuss_count = sum(1 for c in binary_active if draft.answers.get(c.id) == "Discuss")
        pending_count = sum(
            1
            for c in binary_active
            if draft.answers.get(c.id, "") in ("", "Deferred", "Discuss")
        )
        review_expires_at = None

    latest_hist = (p.get("history") or [])[-1] if p.get("history") else None
    last_activity_at = str((latest_hist or {}).get("date") or p.get("updated") or "")
    if latest_hist:
        q = latest_hist.get("question") or ""
        v = latest_hist.get("value") or ""
        act = latest_hist.get("action") or "update"
        last_activity_summary = f"{latest_hist.get('actor', 'User')}: {act} {q} {v}".strip()[:240]
    else:
        last_activity_summary = ""

    accepted_features = [
        dict(
            card_id=c.id,
            question=c.question,
            additional_cost_minor=0 if c.included else c.price,
            effort_person_days=float(c.days),
            included_in_base=c.included,
        )
        for c in draft.cards
        if c.id in state["active"]
        and c.kind == "binary"
        and draft.answers.get(c.id) == "Include"
    ]
    rejected_features = [
        dict(
            card_id=c.id,
            question=c.question,
            additional_cost_minor=0 if c.included else c.price,
            effort_person_days=float(c.days),
        )
        for c in draft.cards
        if c.id in state["active"]
        and c.kind == "binary"
        and draft.answers.get(c.id) == "Exclude"
    ]

    discuss_cards = [
        cid for cid in state["active"] if draft.answers.get(cid) == "Discuss"
    ]
    threads = open_discussions if open_discussions is not None else []
    if not threads and p.get("threads"):
        threads = [
            dict(
                id=t["id"],
                anchor_key=t.get("anchor", ""),
                title=t.get("kind", "message"),
                status=t.get("status", "open"),
                latest_message=t.get("text", ""),
                actor=t.get("actor", ""),
                date=t.get("date", ""),
            )
            for t in p["threads"]
            if t.get("status", "open") == "open"
        ]

    vs = p.get("versions") or []
    status = vs[-1]["status"] if vs else "Draft"

    return dict(
        project_id=p["id"],
        title=draft.title,
        rev=p["rev"],
        updated=p["updated"],
        status=status,
        archived=bool(p.get("archived", False)),
        review_completion_percentage=completion_pct,
        review_submitted=review_submitted,
        review_active=review_active,
        total_features=total_features,
        accepted_count=accepted_count,
        rejected_count=rejected_count,
        pending_count=pending_count,
        deferred_count=deferred_count,
        discuss_count=discuss_count,
        last_activity_at=last_activity_at,
        last_activity_summary=last_activity_summary,
        review_expires_at=review_expires_at,
        accepted_features=accepted_features,
        rejected_features=rejected_features,
        pending_discussions=len(threads) + len(discuss_cards),
        open_discussion_threads=threads,
        budget=budget,
        timeline=timeline,
        outstanding_conflicts=conflicts,
        readiness=readiness,
        recent_activity=list(reversed((p.get("history") or [])[-20:])),
    )
