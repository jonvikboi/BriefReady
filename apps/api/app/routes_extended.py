"""Extended REST & real-time API routes for BriefReady backend.

Covers developer profile management, project RBAC memberships, granular requirement
and estimate management, OR-Tools CP-SAT scope recommendations, requirement-anchored
discussions, meeting proposals & auto-agendas, immutable brief versions, AI-assisted
scope-change analysis, delta review generation, copyable brief exports, polling
dashboard summaries, and authenticated Server-Sent Events (SSE) with reconnection recovery.
"""

import asyncio
import json
import time
from typing import Callable

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse

from .budget import (
    build_conflicts,
    build_dashboard_summary,
    compute_budget_breakdown,
    compute_readiness,
    compute_timeline,
)
from .collaboration import (
    append_discussion_message,
    confirm_meeting_outcome,
    create_discussion_thread,
    create_meeting_proposal,
    generate_meeting_agenda,
    list_discussions,
    list_meeting_proposals,
    record_provisional_meeting_outcome,
    resolve_discussion_thread,
)
from .deps import (
    current_actor,
    current_user_email,
    require_project_access,
    verify_guest_session,
)
from .domain import analyse, calculate, now
from .optimizer import recommend_scope
from .provider import enhance
from .realtime import broker, format_sse
from .schemas import (
    Action,
    Analysis,
    BudgetOptimizeRequest,
    DeltaReviewCreateRequest,
    DiscussionCreateRequest,
    DiscussionMessageRequest,
    DiscussionResolveRequest,
    Draft,
    FeatureEstimatePatchRequest,
    InstantShareRequest,
    Item,
    MeetingOutcomeConfirmRequest,
    MeetingOutcomeRequest,
    MeetingProposalCreateRequest,
    MemberInviteRequest,
    MemberRoleUpdate,
    ProfileUpdate,
    ProjectFromMessageRequest,
    ProjectMetadataPatch,
    RequirementCreateRequest,
    RequirementDeleteRequest,
    RequirementPatchRequest,
    ReviewSessionCreateRequest,
    ScopeChangeAnalyzeRequest,
    Source,
)
from .services import (
    _classify_scope_request,
    create_delta_review_for_changes,
    create_review_session,
    export_brief,
    invalidate,
    mutate,
    new,
    update,
    view,
)
from .storage import (
    MAX_GUEST_PROJECTS,
    add_member,
    deny,
    digest,
    ensure_profile,
    get_guest_expiry_for_owner,
    get_project_role,
    list_accessible_project_ids,
    list_members,
    load,
    remote,
    remove_member,
    save,
    transaction,
    update_member_role,
    update_profile,
)

router = APIRouter()


def _publish_after_commit(project_snapshot: dict, event_type: str, open_discussions: list[dict] | None = None):
    summary = build_dashboard_summary(project_snapshot, open_discussions=open_discussions)
    broker.publish(project_snapshot["id"], event_type, project_snapshot["rev"], summary)
    return summary


def _conflict_response(p: dict, public: bool = False) -> JSONResponse:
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


def _apply_versioned_mutation(
    db,
    p: dict,
    rev: int,
    key: str,
    action_name: str,
    actor: str,
    fn: Callable[[], dict],
    entity_id: str = "",
    summary_text: str = "",
    public: bool = False,
):
    if key in p["keys"]:
        return dict(replayed=True, project=view(p, public), data={})
    if rev != p["rev"]:
        return _conflict_response(p, public)
    extra = fn() or {}
    p["rev"] += 1
    p["updated"] = now()
    p["keys"].append(key)
    d = Draft(**p["draft"])
    p["history"].append(
        dict(
            actor=actor,
            date=now(),
            action=action_name,
            id=entity_id,
            value=summary_text[:500],
            rev=p["rev"],
            estimate=calculate(d)["total"],
            currency=d.currency,
            version=0,
            question="",
        )
    )
    save(db, p)
    return dict(replayed=False, project=view(p, public), data=extra)


# ---------------------------------------------------------------------------
# Session Restoration & Developer Profile Management
# ---------------------------------------------------------------------------


@router.get("/auth/session")
def get_auth_session(req: Request):
    with transaction() as db:
        try:
            email = current_user_email(db, req)
            profile = ensure_profile(db, email)
            return dict(authenticated=True, profile=profile, remote_auth=remote())
        except Exception:
            return dict(authenticated=False, profile=None, remote_auth=remote())


@router.get("/profile")
def get_profile(req: Request):
    with transaction() as db:
        email = current_user_email(db, req)
        return ensure_profile(db, email)


@router.patch("/profile")
@router.put("/profile")
def patch_profile(patch: ProfileUpdate, req: Request):
    with transaction() as db:
        email = current_user_email(db, req)
        return update_profile(db, email, patch)


# ---------------------------------------------------------------------------
# Project Creation From Client Message + Metadata Patch + RBAC Members
# ---------------------------------------------------------------------------


@router.post("/projects/from-message")
async def create_project_from_message(body: ProjectFromMessageRequest, req: Request):
    if not body.text.strip():
        deny("Enter a client message.", 422)
    with transaction() as db:
        owner = current_actor(db, req)
        pid = digest(owner + ":" + body.key)[:32]
        existing = db("select id from projects where id=?", pid).fetchone()
        if existing:
            p = load(db, pid, owner)
            return dict(
                project=view(p),
                dashboard=build_dashboard_summary(p),
                replayed=True,
            )
        if owner.startswith("guest:") and len(list_accessible_project_ids(db, owner)) >= MAX_GUEST_PROJECTS:
            deny("Guest workspace limit reached. Sign in to create more projects.", 429)

    custom_title = bool(body.title.strip() and body.title.strip() != "Untitled project")
    # Run existing AI analysis service outside the DB write lock
    draft = await enhance(
        analyse(
            Analysis(
                text=body.text,
                manual=body.manual,
                title=body.title,
                client=body.client,
            )
        ),
        custom_title=custom_title,
    )
    if body.currency is not None:
        draft.currency = body.currency
    if body.base_estimate_minor is not None:
        draft.base = body.base_estimate_minor
    if body.stated_budget_minor is not None:
        draft.budget = body.stated_budget_minor

    with transaction() as db:
        owner = current_actor(db, req)
        pid = digest(owner + ":" + body.key)[:32]
        if db("select id from projects where id=?", pid).fetchone():
            p = load(db, pid, owner)
            return dict(
                project=view(p),
                dashboard=build_dashboard_summary(p),
                replayed=True,
            )
        p = new(draft, owner)
        p["id"] = pid
        p["history"].append(
            dict(
                actor="Developer",
                date=now(),
                action="create_from_message",
                id=pid,
                value=draft.title,
                rev=0,
                estimate=calculate(draft)["total"],
                currency=draft.currency,
                version=0,
                question="",
            )
        )
        save(db, p)
        result_view = view(p)
        summary = build_dashboard_summary(p)
    broker.publish(p["id"], "project_created", p["rev"], summary)
    return dict(project=result_view, dashboard=summary, replayed=False)


@router.post("/projects/instant-share")
def instant_share_project(body: InstantShareRequest, req: Request):
    """Create a project, save selected features, and generate a client review link in one atomic step."""
    with transaction() as db:
        owner = current_actor(db, req)
        pid = digest(owner + ":" + body.key)[:32]
        existing = db("select id from projects where id=?", pid).fetchone()
        if existing:
            p = load(db, pid, owner)
            open_disc = list_discussions(db, pid, status="open")
            summary = build_dashboard_summary(p, open_discussions=open_disc)
            is_guest = owner.startswith("guest:")
            return dict(
                project={
                    **view(p),
                    "role": get_project_role(db, pid, owner, p["owner"]),
                    "guest": is_guest,
                    "guest_expires": get_guest_expiry_for_owner(db, owner) if is_guest else None,
                    "dashboard": summary,
                },
                token="",
                review_url_path="",
                expires=p["review"]["expires"] if p.get("review") else None,
                dashboard=summary,
                replayed=True,
            )
        if owner.startswith("guest:") and len(list_accessible_project_ids(db, owner)) >= MAX_GUEST_PROJECTS:
            deny("Guest workspace limit reached. Sign in to create more projects.", 429)

        selected_set = set(body.card_ids)
        d = body.draft.model_copy(deep=True)
        for c in d.cards:
            c.selected = c.id in selected_set

        p = new(d, owner)
        p["id"] = pid
        save(db, p)
        token = create_review_session(db, p, d, body.card_ids, 86400 * body.days)
        p["rev"] = 1
        p["updated"] = now()
        p["keys"].append(body.key)
        p["history"].append(
            dict(
                actor="Guest developer" if owner.startswith("guest:") else f"Developer ({owner})",
                date=now(),
                action="instant_share",
                id=pid,
                value=f"Created review link ({len(body.card_ids)} features)",
                rev=p["rev"],
                estimate=calculate(Draft(**p["draft"]))["total"],
                currency=d.currency,
                version=0,
                question="",
            )
        )
        save(db, p)
        open_disc = list_discussions(db, pid, status="open")
        summary = build_dashboard_summary(p, open_discussions=open_disc)
        is_guest = owner.startswith("guest:")
        proj_view = {
            **view(p),
            "role": "owner",
            "guest": is_guest,
            "guest_expires": get_guest_expiry_for_owner(db, owner) if is_guest else None,
            "dashboard": summary,
        }
        expires = p["review"]["expires"]
    broker.publish(pid, "review_created", proj_view["rev"], summary)
    return dict(
        project=proj_view,
        token=token,
        review_url_path=f"/review/{token}",
        expires=expires,
        dashboard=summary,
        replayed=False,
    )


@router.post("/projects/{pid}/regenerate")
async def regenerate_project_features(pid: str, body: RequirementDeleteRequest, req: Request):
    """Regenerate AI feature suggestions from the original client message while keeping custom features."""
    with transaction() as db:
        p, actor = require_project_access(db, pid, req, roles=("owner", "editor"))
        if body.key in p["keys"]:
            open_disc = list_discussions(db, pid, status="open")
            summary = build_dashboard_summary(p, open_discussions=open_disc)
            is_guest = p.get("owner", "").startswith("guest:")
            return {
                **view(p),
                "role": get_project_role(db, pid, actor, p["owner"]),
                "guest": is_guest,
                "guest_expires": get_guest_expiry_for_owner(db, p["owner"]) if is_guest else None,
                "dashboard": summary,
            }
        if body.rev != p["rev"]:
            return _conflict_response(p)
        d_cur = Draft(**p["draft"])
        if not d_cur.sources:
            deny("Original client message is required to regenerate features.", 422)
        source_text = d_cur.sources[0].text
        title = d_cur.title
        client_name = d_cur.client

    fresh = await enhance(
        analyse(Analysis(text=source_text, title=title, client=client_name)),
        custom_title=bool(title and title != "Untitled project"),
    )

    with transaction() as db:
        p, actor = require_project_access(db, pid, req, roles=("owner", "editor"))
        if body.key in p["keys"]:
            open_disc = list_discussions(db, pid, status="open")
            summary = build_dashboard_summary(p, open_discussions=open_disc)
            is_guest = p.get("owner", "").startswith("guest:")
            return {
                **view(p),
                "role": get_project_role(db, pid, actor, p["owner"]),
                "guest": is_guest,
                "guest_expires": get_guest_expiry_for_owner(db, p["owner"]) if is_guest else None,
                "dashboard": summary,
            }
        if body.rev != p["rev"]:
            return _conflict_response(p)

        def apply_regen():
            d = Draft(**p["draft"])
            custom_cards = [c for c in d.cards if c.source_type == "custom"]
            custom_titles = {c.question.strip().lower() for c in custom_cards}
            new_cards = [
                c
                for c in fresh.cards
                if c.question.strip().lower() not in custom_titles
            ]
            d.cards = new_cards + custom_cards
            d.mode = fresh.mode
            d.model = fresh.model
            d.warnings = fresh.warnings
            update(p, d)
            return {}

        res = _apply_versioned_mutation(
            db,
            p,
            body.rev,
            body.key,
            "regenerate_features",
            f"Developer ({actor})",
            apply_regen,
            entity_id=pid,
            summary_text="Regenerated feature suggestions",
        )
        if isinstance(res, JSONResponse):
            return res
        open_disc = list_discussions(db, pid, status="open")
        snap = dict(p)
        summary = build_dashboard_summary(snap, open_discussions=open_disc)
        is_guest = snap.get("owner", "").startswith("guest:")
        out = {
            **res["project"],
            "role": get_project_role(db, pid, actor, snap["owner"]),
            "guest": is_guest,
            "guest_expires": get_guest_expiry_for_owner(db, snap["owner"]) if is_guest else None,
            "dashboard": summary,
        }
    if not res["replayed"]:
        _publish_after_commit(snap, "features_regenerated", open_disc)
    return out


@router.patch("/projects/{pid}")
def patch_project_metadata(pid: str, body: ProjectMetadataPatch, req: Request):
    with transaction() as db:
        p, email = require_project_access(db, pid, req, roles=("owner", "editor"))

        def apply_patch():
            d = Draft(**p["draft"])
            if body.title is not None:
                d.title = body.title
            if body.client is not None:
                d.client = body.client
            if body.overview is not None:
                d.overview = body.overview
            if body.timeline is not None:
                d.timeline = body.timeline
            if body.acceptance is not None:
                d.acceptance = body.acceptance
            if body.currency is not None and body.currency != d.currency:
                if any(c.price is not None for c in d.cards):
                    deny("Clear all extra amounts before changing currency.", 409)
                d.currency = body.currency
            if body.clear_budget:
                d.budget = None
            elif body.budget is not None:
                d.budget = body.budget
            if body.clear_base:
                d.base = None
            elif body.base is not None:
                d.base = body.base
            if body.clear_agreed:
                d.agreed = None
            elif body.agreed is not None:
                d.agreed = body.agreed
            update(p, d)
            return {}

        res = _apply_versioned_mutation(
            db,
            p,
            body.rev,
            body.key,
            "patch_project",
            f"Developer ({email})",
            apply_patch,
            entity_id=pid,
            summary_text=body.title or "Updated project details",
        )
        if isinstance(res, JSONResponse):
            return res
        open_disc = list_discussions(db, pid, status="open")
        snap = dict(p)
    if not res["replayed"]:
        _publish_after_commit(snap, "project_updated", open_disc)
    return res["project"]


@router.get("/projects/{pid}/members")
def get_project_members(pid: str, req: Request):
    with transaction() as db:
        require_project_access(db, pid, req, roles=("owner", "editor", "viewer"))
        return dict(project_id=pid, members=list_members(db, pid))


@router.post("/projects/{pid}/members")
def invite_project_member(pid: str, body: MemberInviteRequest, req: Request):
    with transaction() as db:
        _, email = require_project_access(db, pid, req, roles=("owner",))
        if email.startswith("guest:"):
            deny("Create an account or sign in to invite team members.", 403)
        member = add_member(db, pid, body.email, body.role, invited_by=email)
        return member


@router.patch("/projects/{pid}/members/{member_email}")
def patch_project_member(pid: str, member_email: str, body: MemberRoleUpdate, req: Request):
    with transaction() as db:
        require_project_access(db, pid, req, roles=("owner",))
        return update_member_role(db, pid, member_email, body.role)


@router.delete("/projects/{pid}/members/{member_email}")
def delete_project_member(pid: str, member_email: str, req: Request):
    with transaction() as db:
        require_project_access(db, pid, req, roles=("owner",))
        remove_member(db, pid, member_email)
        return dict(removed=member_email.strip().lower())


# ---------------------------------------------------------------------------
# Granular Requirements Management
# ---------------------------------------------------------------------------


@router.get("/projects/{pid}/requirements")
def list_project_requirements(pid: str, req: Request):
    with transaction() as db:
        p, _ = require_project_access(db, pid, req, roles=("owner", "editor", "viewer"))
        d = Draft(**p["draft"])
        req_meta = (p.get("meta") or {}).get("requirements") or {}
        items = []
        for i in d.items:
            rm = req_meta.get(i.id) or {}
            items.append(
                {
                    **i.model_dump(),
                    "priority": int(rm.get("priority", 3)),
                    "mandatory": bool(rm.get("mandatory", False)),
                }
            )
        return dict(project_id=pid, rev=p["rev"], requirements=items)


@router.post("/projects/{pid}/requirements/add")
def add_project_requirement(pid: str, body: RequirementCreateRequest, req: Request):
    with transaction() as db:
        p, email = require_project_access(db, pid, req, roles=("owner", "editor"))
        created_item = {}

        def apply_add():
            d = Draft(**p["draft"])
            item = Item(
                title=body.title,
                detail=body.detail,
                origin="Developer entry",
                classification=body.classification,
                section=body.section,
                verification="Human verified",
            )
            d.items.append(item)
            p.setdefault("meta", {}).setdefault("requirements", {})[item.id] = dict(
                priority=body.priority, mandatory=body.mandatory
            )
            update(p, d)
            created_item["item"] = {
                **item.model_dump(),
                "priority": body.priority,
                "mandatory": body.mandatory,
            }
            return created_item

        res = _apply_versioned_mutation(
            db,
            p,
            body.rev,
            body.key,
            "add_requirement",
            f"Developer ({email})",
            apply_add,
            summary_text=body.title,
        )
        if isinstance(res, JSONResponse):
            return res
        open_disc = list_discussions(db, pid, status="open")
        snap = dict(p)
    if not res["replayed"]:
        _publish_after_commit(snap, "requirement_added", open_disc)
    return dict(project=res["project"], requirement=res["data"].get("item"))


@router.patch("/projects/{pid}/requirements/{req_id}")
def patch_project_requirement(
    pid: str, req_id: str, body: RequirementPatchRequest, req: Request
):
    with transaction() as db:
        p, email = require_project_access(db, pid, req, roles=("owner", "editor"))

        def apply_patch():
            d = Draft(**p["draft"])
            target = next((i for i in d.items if i.id == req_id), None)
            if not target:
                deny("Requirement not found.", 404)
            if body.title is not None:
                target.title = body.title
            if body.detail is not None:
                target.detail = body.detail
            if body.classification is not None:
                target.classification = body.classification
            if body.section is not None:
                target.section = body.section
            if body.done is not None:
                target.done = body.done
            rm = p.setdefault("meta", {}).setdefault("requirements", {}).setdefault(
                req_id, {"priority": 3, "mandatory": False}
            )
            if body.priority is not None:
                rm["priority"] = body.priority
            if body.mandatory is not None:
                rm["mandatory"] = body.mandatory
            update(p, d)
            updated_item = next(i for i in Draft(**p["draft"]).items if i.id == req_id)
            return dict(requirement={**updated_item.model_dump(), **rm})

        res = _apply_versioned_mutation(
            db,
            p,
            body.rev,
            body.key,
            "update_requirement",
            f"Developer ({email})",
            apply_patch,
            entity_id=req_id,
            summary_text=body.title or "Updated requirement",
        )
        if isinstance(res, JSONResponse):
            return res
        open_disc = list_discussions(db, pid, status="open")
        snap = dict(p)
    if not res["replayed"]:
        _publish_after_commit(snap, "requirement_updated", open_disc)
    return dict(project=res["project"], requirement=res["data"].get("requirement"))


@router.delete("/projects/{pid}/requirements/{req_id}")
def delete_project_requirement(
    pid: str, req_id: str, body: RequirementDeleteRequest, req: Request
):
    with transaction() as db:
        p, email = require_project_access(db, pid, req, roles=("owner", "editor"))

        def apply_del():
            d = Draft(**p["draft"])
            target = next((i for i in d.items if i.id == req_id), None)
            if not target:
                deny("Requirement not found.", 404)
            d.items = [i for i in d.items if i.id != req_id]
            for c in d.cards:
                if c.item == req_id:
                    c.item = ""
            (p.get("meta") or {}).get("requirements", {}).pop(req_id, None)
            update(p, d)
            return dict(deleted_id=req_id, deleted_title=target.title)

        res = _apply_versioned_mutation(
            db,
            p,
            body.rev,
            body.key,
            "remove_requirement",
            f"Developer ({email})",
            apply_del,
            entity_id=req_id,
            summary_text="Removed requirement suggestion",
        )
        if isinstance(res, JSONResponse):
            return res
        open_disc = list_discussions(db, pid, status="open")
        snap = dict(p)
    if not res["replayed"]:
        _publish_after_commit(snap, "requirement_removed", open_disc)
    return dict(project=res["project"], deleted_id=req_id)


# ---------------------------------------------------------------------------
# Budget, Feasibility, Feature Estimates & OR-Tools CP-SAT Recommendations
# ---------------------------------------------------------------------------


@router.get("/projects/{pid}/estimates")
def get_project_estimates(pid: str, req: Request):
    with transaction() as db:
        p, _ = require_project_access(db, pid, req, roles=("owner", "editor", "viewer"))
        d = Draft(**p["draft"])
        state = calculate(d)
        est_meta = (p.get("meta") or {}).get("estimates") or {}
        conflicts = build_conflicts(d, state)
        return dict(
            project_id=pid,
            rev=p["rev"],
            budget=compute_budget_breakdown(d, state, est_meta),
            timeline=compute_timeline(d, state, est_meta),
            conflicts=conflicts,
            readiness=compute_readiness(d, state, conflicts),
        )


@router.patch("/projects/{pid}/estimates/{card_id}")
def patch_feature_estimate(
    pid: str, card_id: str, body: FeatureEstimatePatchRequest, req: Request
):
    with transaction() as db:
        p, email = require_project_access(db, pid, req, roles=("owner", "editor"))

        def apply_patch():
            d = Draft(**p["draft"])
            card = next((c for c in d.cards if c.id == card_id), None)
            if not card:
                deny("Feature card not found.", 404)
            if body.clear_cost:
                card.price = None
            elif body.additional_cost_minor is not None:
                card.price = body.additional_cost_minor
            if body.effort_person_days is not None:
                card.days = body.effort_person_days
            if body.included_in_base is not None:
                card.included = body.included_in_base
            em = p.setdefault("meta", {}).setdefault("estimates", {}).setdefault(
                card_id, {"parallel_track": "main", "priority": 3, "mandatory": False}
            )
            if body.parallel_track is not None:
                em["parallel_track"] = body.parallel_track
            if body.priority is not None:
                em["priority"] = body.priority
            if body.mandatory is not None:
                em["mandatory"] = body.mandatory
            update(p, d)
            new_d = Draft(**p["draft"])
            new_state = calculate(new_d)
            est_meta = (p.get("meta") or {}).get("estimates") or {}
            return dict(
                budget=compute_budget_breakdown(new_d, new_state, est_meta),
                timeline=compute_timeline(new_d, new_state, est_meta),
            )

        res = _apply_versioned_mutation(
            db,
            p,
            body.rev,
            body.key,
            "update_feature_estimate",
            f"Developer ({email})",
            apply_patch,
            entity_id=card_id,
            summary_text="Updated feature estimate",
        )
        if isinstance(res, JSONResponse):
            return res
        open_disc = list_discussions(db, pid, status="open")
        snap = dict(p)
    if not res["replayed"]:
        _publish_after_commit(snap, "estimate_updated", open_disc)
    return dict(project=res["project"], **res["data"])


@router.post("/projects/{pid}/optimize")
def optimize_project_scope(pid: str, body: BudgetOptimizeRequest, req: Request):
    """Advisory-only Google OR-Tools CP-SAT constraint recommendation."""
    with transaction() as db:
        p, _ = require_project_access(db, pid, req, roles=("owner", "editor", "viewer"))
        d = Draft(**p["draft"])
        est_meta = (p.get("meta") or {}).get("estimates") or {}
        return recommend_scope(
            d,
            est_meta=est_meta,
            max_budget_minor=body.max_budget_minor,
            mandatory_card_ids=body.mandatory_card_ids,
            priority_overrides=body.priorities,
        )


# ---------------------------------------------------------------------------
# Review Sessions & Delta Scope-Change Reviews
# ---------------------------------------------------------------------------


@router.get("/projects/{pid}/review-sessions")
def list_review_sessions(pid: str, req: Request):
    with transaction() as db:
        require_project_access(db, pid, req, roles=("owner", "editor", "viewer"))
        rows = db(
            "select id, status, stale_reason, selected_card_keys, snapshot_currency, snapshot_budget_minor, snapshot_base_minor, is_delta_review, expires_at, submitted_at, revoked_at, created_by, created_at "
            "from review_sessions where project_id=? order by created_at desc",
            pid,
        ).fetchall()
        sessions = []
        for r in rows:
            sessions.append(
                dict(
                    id=str(r[0]),
                    status=r[1],
                    stale_reason=r[2] or "",
                    selected_card_ids=json.loads(r[3]) if isinstance(r[3], str) else (r[3] or []),
                    snapshot_currency=r[4],
                    snapshot_budget_minor=r[5],
                    snapshot_base_minor=r[6],
                    is_delta_review=bool(r[7]),
                    expires_at=str(r[8]),
                    submitted_at=str(r[9]) if r[9] else None,
                    revoked_at=str(r[10]) if r[10] else None,
                    created_by=r[11] or "",
                    created_at=str(r[12]),
                )
            )
        return dict(project_id=pid, sessions=sessions)


@router.post("/projects/{pid}/review-sessions")
def create_configured_review_session(
    pid: str, body: ReviewSessionCreateRequest, req: Request
):
    with transaction() as db:
        p, email = require_project_access(db, pid, req, roles=("owner", "editor"))
        if body.expires_in_hours is not None:
            expires_seconds = body.expires_in_hours * 3600
        else:
            expires_seconds = (body.expires_in_days or 7) * 86400

        def apply_create():
            d = Draft(**p["draft"])
            token = create_review_session(db, p, d, body.card_ids, expires_seconds)
            return dict(
                token=token,
                review_url_path=f"/review/{token}",
                expires=p["review"]["expires"],
                card_ids=body.card_ids,
            )

        res = _apply_versioned_mutation(
            db,
            p,
            body.rev,
            body.key,
            "create_review_session",
            f"Developer ({email})",
            apply_create,
            summary_text=f"Created review link ({len(body.card_ids)} cards)",
        )
        if isinstance(res, JSONResponse):
            return res
        open_disc = list_discussions(db, pid, status="open")
        snap = dict(p)
    if not res["replayed"]:
        _publish_after_commit(snap, "review_created", open_disc)
    return {**res["project"], **res["data"]}


@router.post("/projects/{pid}/reviews/delta")
def create_scope_delta_review(pid: str, body: DeltaReviewCreateRequest, req: Request):
    """Generate a new private review session containing ONLY changed scope decisions."""
    with transaction() as db:
        p, email = require_project_access(db, pid, req, roles=("owner", "editor"))

        def apply_delta():
            token, card_ids = create_delta_review_for_changes(
                db,
                p,
                body.change_ids,
                days=body.days,
                prices_minor=body.prices_minor,
                effort_days=body.effort_days,
            )
            return dict(
                token=token,
                review_url_path=f"/review/{token}",
                card_ids=card_ids,
                is_delta_review=True,
                expires=p["review"]["expires"],
            )

        res = _apply_versioned_mutation(
            db,
            p,
            body.rev,
            body.key,
            "create_delta_review",
            f"Developer ({email})",
            apply_delta,
            summary_text=f"Created delta review for {len(body.change_ids)} scope change(s)",
        )
        if isinstance(res, JSONResponse):
            return res
        open_disc = list_discussions(db, pid, status="open")
        snap = dict(p)
    if not res["replayed"]:
        _publish_after_commit(snap, "delta_review_created", open_disc)
    return {**res["project"], **res["data"]}


# ---------------------------------------------------------------------------
# Discussions & Meeting Proposals (Developer)
# ---------------------------------------------------------------------------


@router.get("/projects/{pid}/discussions/threads")
def get_project_discussions(
    pid: str,
    req: Request,
    status: str | None = Query(default=None),
    requirement_id: str | None = Query(default=None),
):
    with transaction() as db:
        require_project_access(db, pid, req, roles=("owner", "editor", "viewer"))
        return dict(
            project_id=pid,
            discussions=list_discussions(
                db, pid, status=status, requirement_id=requirement_id
            ),
        )


@router.post("/projects/{pid}/discussions/threads")
def create_project_discussion(pid: str, body: DiscussionCreateRequest, req: Request):
    with transaction() as db:
        p, email = require_project_access(db, pid, req, roles=("owner", "editor"))

        def apply_create():
            thread = create_discussion_thread(
                db,
                p,
                actor=f"Developer ({email})",
                message=body.message,
                requirement_id=body.requirement_id,
                title=body.title,
                internal_only=body.internal_only,
            )
            return dict(discussion=thread)

        res = _apply_versioned_mutation(
            db,
            p,
            body.rev,
            body.key,
            "create_discussion",
            f"Developer ({email})",
            apply_create,
            entity_id=body.requirement_id,
            summary_text=body.title or body.message[:120],
        )
        if isinstance(res, JSONResponse):
            return res
        open_disc = list_discussions(db, pid, status="open")
        snap = dict(p)
    if not res["replayed"]:
        _publish_after_commit(snap, "discussion_created", open_disc)
    return dict(project=res["project"], discussion=res["data"].get("discussion"))


@router.post("/projects/{pid}/discussions/threads/{discussion_id}/messages")
def add_project_discussion_message(
    pid: str, discussion_id: str, body: DiscussionMessageRequest, req: Request
):
    with transaction() as db:
        p, email = require_project_access(db, pid, req, roles=("owner", "editor"))

        def apply_msg():
            thread = append_discussion_message(
                db, pid, discussion_id, actor=f"Developer ({email})", message=body.message
            )
            return dict(discussion=thread)

        res = _apply_versioned_mutation(
            db,
            p,
            body.rev,
            body.key,
            "discussion_message",
            f"Developer ({email})",
            apply_msg,
            entity_id=discussion_id,
            summary_text=body.message[:120],
        )
        if isinstance(res, JSONResponse):
            return res
        open_disc = list_discussions(db, pid, status="open")
        snap = dict(p)
    if not res["replayed"]:
        _publish_after_commit(snap, "discussion_message", open_disc)
    return dict(project=res["project"], discussion=res["data"].get("discussion"))


@router.post("/projects/{pid}/discussions/threads/{discussion_id}/resolve")
def resolve_project_discussion(
    pid: str, discussion_id: str, body: DiscussionResolveRequest, req: Request
):
    with transaction() as db:
        p, email = require_project_access(db, pid, req, roles=("owner", "editor"))

        def apply_resolve():
            thread = resolve_discussion_thread(
                db, pid, discussion_id, actor=email, resolved=body.resolved
            )
            return dict(discussion=thread)

        res = _apply_versioned_mutation(
            db,
            p,
            body.rev,
            body.key,
            "resolve_discussion" if body.resolved else "reopen_discussion",
            f"Developer ({email})",
            apply_resolve,
            entity_id=discussion_id,
            summary_text="Resolved discussion" if body.resolved else "Reopened discussion",
        )
        if isinstance(res, JSONResponse):
            return res
        open_disc = list_discussions(db, pid, status="open")
        snap = dict(p)
    if not res["replayed"]:
        _publish_after_commit(snap, "discussion_updated", open_disc)
    return dict(project=res["project"], discussion=res["data"].get("discussion"))


@router.get("/projects/{pid}/meetings/agenda")
def get_project_meeting_agenda(pid: str, req: Request):
    with transaction() as db:
        p, _ = require_project_access(db, pid, req, roles=("owner", "editor", "viewer"))
        return dict(project_id=pid, agenda=generate_meeting_agenda(db, p))


@router.get("/projects/{pid}/meetings/proposals")
def get_project_meeting_proposals(pid: str, req: Request):
    with transaction() as db:
        require_project_access(db, pid, req, roles=("owner", "editor", "viewer"))
        return dict(project_id=pid, meetings=list_meeting_proposals(db, pid))


@router.post("/projects/{pid}/meetings/proposals")
def post_project_meeting_proposal(
    pid: str, body: MeetingProposalCreateRequest, req: Request
):
    with transaction() as db:
        p, email = require_project_access(db, pid, req, roles=("owner", "editor"))

        def apply_create():
            proposal = create_meeting_proposal(
                db,
                p,
                actor=f"Developer ({email})",
                title=body.title,
                proposed_slots=[s.model_dump() for s in body.proposed_slots],
                tz=body.timezone,
                discussion_id=body.discussion_id,
                include_auto_agenda=body.include_auto_agenda,
                extra_agenda_items=body.extra_agenda_items,
            )
            return dict(meeting=proposal)

        res = _apply_versioned_mutation(
            db,
            p,
            body.rev,
            body.key,
            "create_meeting_proposal",
            f"Developer ({email})",
            apply_create,
            summary_text=body.title,
        )
        if isinstance(res, JSONResponse):
            return res
        open_disc = list_discussions(db, pid, status="open")
        snap = dict(p)
    if not res["replayed"]:
        _publish_after_commit(snap, "meeting_proposed", open_disc)
    return dict(project=res["project"], meeting=res["data"].get("meeting"))


@router.post("/projects/{pid}/meetings/proposals/{meeting_id}/outcome")
def post_meeting_outcome(
    pid: str, meeting_id: str, body: MeetingOutcomeRequest, req: Request
):
    with transaction() as db:
        p, email = require_project_access(db, pid, req, roles=("owner", "editor"))

        def apply_outcome():
            meeting = record_provisional_meeting_outcome(
                db, pid, meeting_id, actor="Developer", outcome=body.outcome
            )
            return dict(meeting=meeting)

        res = _apply_versioned_mutation(
            db,
            p,
            body.rev,
            body.key,
            "record_meeting_outcome",
            f"Developer ({email})",
            apply_outcome,
            entity_id=meeting_id,
            summary_text=body.outcome[:160],
        )
        if isinstance(res, JSONResponse):
            return res
        open_disc = list_discussions(db, pid, status="open")
        snap = dict(p)
    if not res["replayed"]:
        _publish_after_commit(snap, "meeting_outcome_recorded", open_disc)
    return dict(project=res["project"], meeting=res["data"].get("meeting"))


@router.post("/projects/{pid}/meetings/proposals/{meeting_id}/outcome/confirm")
def developer_confirm_meeting_outcome(
    pid: str, meeting_id: str, body: MeetingOutcomeConfirmRequest, req: Request
):
    with transaction() as db:
        p, email = require_project_access(db, pid, req, roles=("owner", "editor"))

        def apply_confirm():
            meeting, applied = confirm_meeting_outcome(db, p, meeting_id, actor="Developer")
            return dict(meeting=meeting, applied_to_draft=applied)

        res = _apply_versioned_mutation(
            db,
            p,
            body.rev,
            body.key,
            "confirm_meeting_outcome",
            f"Developer ({email})",
            apply_confirm,
            entity_id=meeting_id,
            summary_text="Developer confirmed meeting outcome",
        )
        if isinstance(res, JSONResponse):
            return res
        open_disc = list_discussions(db, pid, status="open")
        snap = dict(p)
    if not res["replayed"]:
        _publish_after_commit(snap, "meeting_outcome_confirmed", open_disc)
    return dict(
        project=res["project"],
        meeting=res["data"].get("meeting"),
        applied_to_draft=res["data"].get("applied_to_draft", False),
    )


# ---------------------------------------------------------------------------
# Brief Export, Immutable Versions, Approvals & Scope Change Analysis
# ---------------------------------------------------------------------------


@router.get("/projects/{pid}/brief/export")
def get_project_brief_export(pid: str, req: Request):
    """Export a clean brief without sharing or creating a client review link."""
    with transaction() as db:
        p, _ = require_project_access(db, pid, req, roles=("owner", "editor", "viewer"))
        return export_brief(p)


@router.get("/projects/{pid}/versions/list")
def list_project_versions(pid: str, req: Request):
    with transaction() as db:
        p, _ = require_project_access(db, pid, req, roles=("owner", "editor", "viewer"))
        return dict(
            project_id=pid,
            rev=p["rev"],
            versions=[
                {k: v for k, v in ver.items() if k != "link"}
                for ver in p.get("versions") or []
            ],
        )


@router.get("/projects/{pid}/versions/{version_number}")
def get_project_version(pid: str, version_number: int, req: Request):
    with transaction() as db:
        p, _ = require_project_access(db, pid, req, roles=("owner", "editor", "viewer"))
        ver = next(
            (v for v in p.get("versions") or [] if int(v["number"]) == version_number),
            None,
        )
        if not ver:
            deny("Brief version not found.", 404)
        return {k: v for k, v in ver.items() if k != "link"}


@router.post("/projects/{pid}/versions/{version_number}/confirm")
def developer_confirm_version(pid: str, version_number: int, body: Action, req: Request):
    with transaction() as db:
        p, _ = require_project_access(db, pid, req, roles=("owner", "editor"))
        if body.key in p["keys"]:
            return view(p)
        if body.rev != p["rev"]:
            return _conflict_response(p)
        action = Action(rev=body.rev, key=body.key, version=version_number)
        mutate(db, p, "confirm", action, public=False)
        save(db, p)
        open_disc = list_discussions(db, pid, status="open")
        snap = dict(p)
        out = view(p)
    _publish_after_commit(snap, "version_confirmed", open_disc)
    return out


@router.get("/projects/{pid}/scope-changes")
def list_scope_changes(pid: str, req: Request):
    with transaction() as db:
        p, _ = require_project_access(db, pid, req, roles=("owner", "editor", "viewer"))
        return dict(project_id=pid, changes=p.get("changes") or [])


@router.post("/projects/{pid}/scope-changes/analyze")
async def analyze_scope_change(
    pid: str, body: ScopeChangeAnalyzeRequest, req: Request
):
    """Compare a subsequent client message against the latest confirmed version."""
    with transaction() as db:
        p, email = require_project_access(db, pid, req, roles=("owner", "editor"))
        if body.key in p["keys"]:
            return dict(project=view(p), changes=p.get("changes") or [], replayed=True)
        if body.rev != p["rev"]:
            return _conflict_response(p)
        baseline = next(
            (v for v in reversed(p.get("versions") or []) if v["status"] == "Confirmed"),
            None,
        )
        if not baseline:
            deny("A confirmed brief version is required before comparing scope changes.", 409)

    ai_draft = None
    if body.use_ai:
        ai_draft = await enhance(analyse(Analysis(text=body.message)))

    with transaction() as db:
        p, email = require_project_access(db, pid, req, roles=("owner", "editor"))

        def apply_analysis():
            baseline_cur = next(
                (v for v in reversed(p.get("versions") or []) if v["status"] == "Confirmed"),
                None,
            )
            if not baseline_cur:
                deny("A confirmed brief version is required.", 409)
            d = Draft(**p["draft"])
            src = Source(text=body.message, date=now())
            d.sources.append(src)
            kind, canonical_class, prior_ref = _classify_scope_request(
                baseline_cur, body.message
            )
            entry = dict(
                id=src.id,
                text=body.message,
                prior=prior_ref,
                kind=kind,
                classification=canonical_class,
                baseline=baseline_cur["number"],
                merged=False,
                date=now(),
                extracted_claims=[
                    dict(title=i.title, classification=i.classification)
                    for i in (ai_draft.items if ai_draft else [])
                ],
                analysis_mode=ai_draft.mode if ai_draft else "Rules",
            )
            p["changes"].append(entry)
            p["draft"] = d.model_dump()
            return dict(change=entry)

        res = _apply_versioned_mutation(
            db,
            p,
            body.rev,
            body.key,
            "scope_change_analysis",
            f"Developer ({email})",
            apply_analysis,
            summary_text=body.message[:160],
        )
        if isinstance(res, JSONResponse):
            return res
        open_disc = list_discussions(db, pid, status="open")
        snap = dict(p)
    if not res["replayed"]:
        _publish_after_commit(snap, "scope_change_detected", open_disc)
    return dict(
        project=res["project"],
        change=res["data"].get("change"),
        replayed=res["replayed"],
    )


# ---------------------------------------------------------------------------
# Dashboard Summaries, Activity Logs & Authenticated SSE Realtime Stream
# ---------------------------------------------------------------------------


@router.get("/projects/{pid}/dashboard")
def get_project_dashboard(
    pid: str,
    req: Request,
    since_rev: int | None = Query(default=None, ge=0),
):
    """Authoritative dashboard summary with optional since_rev polling optimization."""
    with transaction() as db:
        p, _ = require_project_access(db, pid, req, roles=("owner", "editor", "viewer"))
        open_disc = list_discussions(db, pid, status="open")
        summary = build_dashboard_summary(p, open_discussions=open_disc)
        changed = since_rev is None or summary["rev"] > since_rev
        return dict(changed=changed, summary=summary)


@router.get("/projects/{pid}/activity")
def get_project_activity(
    pid: str,
    req: Request,
    limit: int = Query(default=50, ge=1, le=200),
):
    with transaction() as db:
        require_project_access(db, pid, req, roles=("owner", "editor", "viewer"))
        rows = db(
            "select id, actor, action, rev, entity_type, entity_id, summary, estimate_minor, currency, metadata, created_at "
            "from activity_logs where project_id=? order by rev desc, created_at desc limit ?",
            pid,
            limit,
        ).fetchall()
        logs = [
            dict(
                id=str(r[0]),
                actor=r[1],
                action=r[2],
                rev=int(r[3]),
                entity_type=r[4],
                entity_id=r[5],
                summary=r[6],
                estimate_minor=r[7],
                currency=r[8],
                metadata=json.loads(r[9]) if isinstance(r[9], str) else (r[9] or {}),
                created_at=str(r[10]),
            )
            for r in rows
        ]
        return dict(project_id=pid, activity=logs)


@router.get("/projects/{pid}/events")
async def stream_project_events(
    pid: str,
    req: Request,
    since_rev: int | None = Query(default=None, ge=0),
    once: bool = Query(default=False),
):
    """Authenticated SSE stream for real-time developer dashboard collaboration.

    Supports Last-Event-ID / since_rev for reconnection and refresh recovery,
    always reading initial/catch-up state from the authoritative database.
    """
    last_id_hdr = req.headers.get("last-event-id", "").strip()
    effective_since = since_rev
    if effective_since is None and last_id_hdr.isdigit():
        effective_since = int(last_id_hdr)

    with transaction() as db:
        p, _ = require_project_access(db, pid, req, roles=("owner", "editor", "viewer"))
        open_disc = list_discussions(db, pid, status="open")
        initial_summary = build_dashboard_summary(p, open_discussions=open_disc)

    async def event_generator():
        sub = broker.subscribe(pid)
        try:
            if effective_since is None or initial_summary["rev"] > effective_since:
                yield format_sse(
                    "dashboard_snapshot",
                    initial_summary["rev"],
                    initial_summary,
                )
            if once:
                return
            while True:
                if await req.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(sub.queue.get(), timeout=15.0)
                    yield format_sse(msg["event"], msg["rev"], msg["data"])
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            broker.unsubscribe(pid, sub)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "private, no-store, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ---------------------------------------------------------------------------
# Public Scoped Client Endpoints (Discussions, Meetings, Version Confirmation)
# ---------------------------------------------------------------------------


@router.get("/public/reviews/discussions")
def get_public_discussions(req: Request):
    with transaction() as db:
        p = verify_guest_session(db, req)
        return dict(
            discussions=list_discussions(
                db,
                p["id"],
                public_only=True,
                review_link_hash=p["review"]["link"],
            )
        )


@router.post("/public/reviews/discussions/{discussion_id}/messages")
def post_public_discussion_message(
    discussion_id: str, body: DiscussionMessageRequest, req: Request
):
    with transaction() as db:
        p = verify_guest_session(db, req)
        pid = p["id"]

        def apply_msg():
            thread = append_discussion_message(
                db,
                pid,
                discussion_id,
                actor="Client link",
                message=body.message,
                public_only=True,
            )
            return dict(discussion=thread)

        res = _apply_versioned_mutation(
            db,
            p,
            body.rev,
            body.key,
            "client_discussion_message",
            "Client link",
            apply_msg,
            entity_id=discussion_id,
            summary_text=body.message[:120],
            public=True,
        )
        if isinstance(res, JSONResponse):
            return res
        open_disc = list_discussions(db, pid, status="open")
        snap = dict(p)
    if not res["replayed"]:
        _publish_after_commit(snap, "client_discussion_message", open_disc)
    return dict(review=res["project"], discussion=res["data"].get("discussion"))


@router.get("/public/reviews/meetings")
def get_public_meetings(req: Request):
    with transaction() as db:
        p = verify_guest_session(db, req)
        return dict(
            meetings=list_meeting_proposals(
                db,
                p["id"],
                public_only=True,
                review_link_hash=p["review"]["link"],
            )
        )


@router.post("/public/reviews/meetings/{meeting_id}/outcome/confirm")
def client_confirm_meeting_outcome(
    meeting_id: str, body: MeetingOutcomeConfirmRequest, req: Request
):
    with transaction() as db:
        p = verify_guest_session(db, req)
        pid = p["id"]

        def apply_confirm():
            meeting, applied = confirm_meeting_outcome(
                db, p, meeting_id, actor="Client link"
            )
            return dict(meeting=meeting, applied_to_draft=applied)

        res = _apply_versioned_mutation(
            db,
            p,
            body.rev,
            body.key,
            "client_confirm_meeting_outcome",
            "Client link",
            apply_confirm,
            entity_id=meeting_id,
            summary_text="Client confirmed meeting outcome",
            public=True,
        )
        if isinstance(res, JSONResponse):
            return res
        open_disc = list_discussions(db, pid, status="open")
        snap = dict(p)
    if not res["replayed"]:
        _publish_after_commit(snap, "meeting_outcome_confirmed", open_disc)
    return dict(
        review=res["project"],
        meeting=res["data"].get("meeting"),
        applied_to_draft=res["data"].get("applied_to_draft", False),
    )


@router.post("/public/reviews/versions/{version_number}/confirm")
def client_confirm_version(version_number: int, body: Action, req: Request):
    with transaction() as db:
        p = verify_guest_session(db, req)
        pid = p["id"]
        if body.key in p["keys"]:
            return view(p, True)
        if body.rev != p["rev"]:
            return _conflict_response(p, True)
        action = Action(rev=body.rev, key=body.key, version=version_number)
        mutate(db, p, "confirm", action, public=True)
        save(db, p)
        open_disc = list_discussions(db, pid, status="open")
        snap = dict(p)
        out = view(p, True)
    _publish_after_commit(snap, "client_version_confirmed", open_disc)
    return out
