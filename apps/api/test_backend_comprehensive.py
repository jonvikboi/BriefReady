"""Comprehensive backend integration, security, concurrency, optimizer, and schema tests.

Covers all requirements for BriefReady backend (Team 141 coders — Joshua Jose):
- Authentication, session restoration, password reset, profile CRUD, mocked Supabase Auth
- Multi-user project RBAC (owner / editor / viewer) & unauthorized rejection
- Project creation from client message (AI/rule analysis + immutable source preservation)
- Private client review links (hashed tokens, expiry, revocation, rate limiting, data minimization)
- Client decisions (answer, modify, resume, undo, submit, idempotency / duplicate prevention)
- Deterministic budget engine (integer minor units, INR 20k/18k/+3k example, parallel timelines)
- Isolated Google OR-Tools CP-SAT constraint optimizer & infeasibility explanations
- Concurrent updates (optimistic 409 conflicts & multi-threaded DB transaction serialization)
- Discussion threads, meeting proposals, auto-agendas, and provisional vs confirmed outcomes
- Immutable brief versions, two-party confirmation, re-draft on edit, critical conflict blocking
- Scope change detection (all 5 canonical classes) & delta review session generation
- Real-time dashboard summaries, SSE reconnection catch-up, event broker & polling fallback
- Normalized relational schema population, cascade delete, and SQL migration checks
"""

from concurrent.futures import ThreadPoolExecutor
import json
import pathlib
import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from .app.realtime import broker
from .app.schemas import Card, Draft, Item, uid
from .main import app, hits

ROOT = "/api/v1"


@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    hits.clear()
    for key in [
        "GROQ_API_KEY",
        "DATABASE_URL",
        "SUPABASE_URL",
        "SUPABASE_SERVER_SECRET",
        "SUPABASE_SERVICE_ROLE_KEY",
    ]:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("DB_PATH", str(tmp_path / "backend_test.db"))
    return tmp_path / "backend_test.db"


def _register(client: TestClient, email: str, password: str = "StrongPass123!"):
    r = client.post(
        f"{ROOT}/auth/register", json=dict(email=email, password=password)
    )
    assert r.status_code == 200, r.text
    return r.json()


def _create_sample_project(client: TestClient, key: str | None = None):
    payload = dict(
        text=(
            "I need a modern clothing e-commerce website like Myntra with online payments. "
            "My budget is ₹20,000. I need it quickly. I will provide the product photos. "
            "Don't include a mobile application."
        ),
        title="Clothing e-commerce shop",
        client="Priya Boutique",
        base_estimate_minor=1800000,
        key=key or f"init-{uid()}",
    )
    r = client.post(f"{ROOT}/projects/from-message", json=payload)
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------------------
# 1. Authentication, Session Restoration, Password Reset, Profile, Supabase Auth
# ---------------------------------------------------------------------------


def test_auth_lifecycle_and_profile_management():
    dev = TestClient(app)
    reg = _register(dev, "joshua@example.org", "InitialPass99!")
    assert reg["email"] == "joshua@example.org"
    assert reg["recovery"]
    token = reg["access_token"]
    assert token

    # Session restoration via cookie
    sess = dev.get(f"{ROOT}/auth/session")
    assert sess.status_code == 200
    assert sess.json()["authenticated"] is True
    assert sess.json()["profile"]["email"] == "joshua@example.org"
    # Credentials must never leak in profile response
    assert "hash" not in sess.text and "salt" not in sess.text and "recovery" not in sess.text

    # Bearer token authentication in a cookieless client
    bearer_client = TestClient(app)
    bearer_client.headers["Authorization"] = f"Bearer {token}"
    prof = bearer_client.get(f"{ROOT}/profile")
    assert prof.status_code == 200
    assert prof.json()["email"] == "joshua@example.org"

    # Update developer profile
    updated = dev.patch(
        f"{ROOT}/profile",
        json=dict(
            full_name="Joshua Jose",
            organization="141 coders - CHRIST University",
            timezone="Asia/Kolkata",
            default_currency="INR",
            bio="Backend architect",
        ),
    )
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Joshua Jose"
    assert updated.json()["timezone"] == "Asia/Kolkata"

    # Sign out invalidates current session
    assert dev.post(f"{ROOT}/auth/signout", json=dict(email="joshua@example.org")).status_code == 200
    assert dev.get(f"{ROOT}/profile").status_code == 401

    # Sign in with password
    login = dev.post(
        f"{ROOT}/auth/signin",
        json=dict(email="joshua@example.org", password="InitialPass99!"),
    )
    assert login.status_code == 200
    old_token = login.json()["access_token"]

    # Password reset invalidates all previous sessions
    reset = dev.post(
        f"{ROOT}/auth/reset",
        json=dict(
            email="joshua@example.org",
            password="UpdatedPass99!",
            code=reg["recovery"],
        ),
    )
    assert reset.status_code == 200
    old_client = TestClient(app)
    old_client.headers["Authorization"] = f"Bearer {old_token}"
    assert old_client.get(f"{ROOT}/profile").status_code == 401

    # Old password rejected, new password succeeds
    fresh = TestClient(app)
    assert (
        fresh.post(
            f"{ROOT}/auth/signin",
            json=dict(email="joshua@example.org", password="InitialPass99!"),
        ).status_code
        == 401
    )
    assert (
        fresh.post(
            f"{ROOT}/auth/signin",
            json=dict(email="joshua@example.org", password="UpdatedPass99!"),
        ).status_code
        == 200
    )


def test_supabase_remote_auth_bearer_verification(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVER_SECRET", "sb_secret_test")

    class FakeResp:
        def __init__(self, ok, payload):
            self.is_success = ok
            self._payload = payload

        def json(self):
            return self._payload

    def fake_get(url, headers=None, timeout=None):
        assert url.endswith("/auth/v1/user")
        if headers.get("Authorization") == "Bearer valid-supabase-jwt":
            return FakeResp(True, {"id": "uuid-1", "email": "supa@example.org"})
        return FakeResp(False, {"error": "invalid"})

    import httpx

    monkeypatch.setattr(httpx, "get", fake_get)

    client = TestClient(app)
    client.headers["Authorization"] = "Bearer valid-supabase-jwt"
    res = client.get(f"{ROOT}/profile")
    assert res.status_code == 200
    assert res.json()["email"] == "supa@example.org"
    assert res.json()["remote_auth"] is True

    bad = TestClient(app)
    bad.headers["Authorization"] = "Bearer forged-jwt"
    assert bad.get(f"{ROOT}/profile").status_code == 401


# ---------------------------------------------------------------------------
# 2. Project Access, RBAC Permissions & Unauthorized Access Rejection
# ---------------------------------------------------------------------------


def test_authorized_project_access_and_rbac_isolation():
    owner, editor, viewer, stranger = [TestClient(app) for _ in range(4)]
    _register(owner, "owner@example.org")
    _register(editor, "editor@example.org")
    _register(viewer, "viewer@example.org")
    _register(stranger, "stranger@example.org")

    created = _create_sample_project(owner)
    pid = created["project"]["id"]
    rev = created["project"]["rev"]

    # Unauthenticated & unauthorized rejections
    anon = TestClient(app)
    assert anon.get(f"{ROOT}/projects/{pid}").status_code == 401
    assert stranger.get(f"{ROOT}/projects/{pid}").status_code == 403
    assert stranger.get(f"{ROOT}/projects/{pid}/dashboard").status_code == 403
    assert stranger.patch(
        f"{ROOT}/projects/{pid}",
        json=dict(rev=rev, key=f"stranger-{uid()}", title="Hacked"),
    ).status_code == 403

    # Owner invites editor & viewer
    inv_ed = owner.post(
        f"{ROOT}/projects/{pid}/members",
        json=dict(email="editor@example.org", role="editor"),
    )
    assert inv_ed.status_code == 200 and inv_ed.json()["role"] == "editor"
    inv_vw = owner.post(
        f"{ROOT}/projects/{pid}/members",
        json=dict(email="viewer@example.org", role="viewer"),
    )
    assert inv_vw.status_code == 200 and inv_vw.json()["role"] == "viewer"

    # Both editor & viewer see project in /projects list
    assert any(p["id"] == pid for p in editor.get(f"{ROOT}/projects").json())
    assert any(p["id"] == pid for p in viewer.get(f"{ROOT}/projects").json())
    assert not any(p["id"] == pid for p in stranger.get(f"{ROOT}/projects").json())

    # Viewer can read dashboard & export brief, but CANNOT edit or invite or delete
    assert viewer.get(f"{ROOT}/projects/{pid}/dashboard").status_code == 200
    assert viewer.get(f"{ROOT}/projects/{pid}/brief/export").status_code == 200
    assert (
        viewer.patch(
            f"{ROOT}/projects/{pid}",
            json=dict(rev=rev, key=f"vw-{uid()}", overview="Unauthorized edit"),
        ).status_code
        == 403
    )
    assert (
        viewer.post(
            f"{ROOT}/projects/{pid}/members",
            json=dict(email="x@example.org", role="viewer"),
        ).status_code
        == 403
    )

    # Editor CAN edit requirements/metadata, but CANNOT invite members or delete project
    ed_patch = editor.patch(
        f"{ROOT}/projects/{pid}",
        json=dict(rev=rev, key=f"ed-{uid()}", timeline="3 weeks"),
    )
    assert ed_patch.status_code == 200
    new_rev = ed_patch.json()["rev"]
    assert (
        editor.post(
            f"{ROOT}/projects/{pid}/members",
            json=dict(email="x@example.org", role="viewer"),
        ).status_code
        == 403
    )
    assert (
        editor.request(
            "DELETE",
            f"{ROOT}/projects/{pid}",
            json=dict(rev=new_rev, key=f"ed-del-{uid()}"),
        ).status_code
        == 403
    )

    # Owner can remove viewer and immediately revoke access
    assert (
        owner.delete(f"{ROOT}/projects/{pid}/members/viewer@example.org").status_code
        == 200
    )
    assert viewer.get(f"{ROOT}/projects/{pid}").status_code == 403

    # Owner can delete project permanently
    assert (
        owner.request(
            "DELETE",
            f"{ROOT}/projects/{pid}",
            json=dict(rev=new_rev, key=f"own-del-{uid()}"),
        ).status_code
        == 200
    )
    assert owner.get(f"{ROOT}/projects/{pid}").status_code == 404


# ---------------------------------------------------------------------------
# 3. Budget Calculations, Parallel Timelines & OR-Tools CP-SAT Optimizer
# ---------------------------------------------------------------------------


def test_budget_engine_worked_example_and_parallel_timelines():
    dev = TestClient(app)
    _register(dev, "budget@example.org")

    tracking = Card(
        question="Add order tracking?",
        reason="Customers can track dispatched orders.",
        kind="binary",
        price=300000,  # INR 3,000
        days=3,
    )
    courier = Card(
        question="Courier webhook sync?",
        kind="binary",
        price=100000,
        days=2,
        parent=tracking.id,
        relation="Follow-up",
    )
    design_polish = Card(
        question="Custom lookbook theme?",
        kind="binary",
        price=0,
        included=True,  # Included in base -> zero additional cost
        days=4,
    )
    draft = Draft(
        title="Clothing Store",
        currency="INR",
        budget=2000000,  # INR 20,000
        base=1800000,  # INR 18,000
        cards=[tracking, courier, design_polish],
    )
    proj = dev.post(
        f"{ROOT}/projects",
        json=dict(rev=0, key=f"create-{uid()}", draft=draft.model_dump()),
    ).json()
    pid = proj["id"]
    rev = proj["rev"]

    # Assign parallel tracks: tracking & courier on 'backend', design_polish on 'design'
    r1 = dev.patch(
        f"{ROOT}/projects/{pid}/estimates/{tracking.id}",
        json=dict(rev=rev, key=f"tr1-{uid()}", parallel_track="backend", priority=4),
    )
    assert r1.status_code == 200
    rev = r1.json()["project"]["rev"]

    r2 = dev.patch(
        f"{ROOT}/projects/{pid}/estimates/{courier.id}",
        json=dict(rev=rev, key=f"tr2-{uid()}", parallel_track="backend", priority=2),
    )
    assert r2.status_code == 200
    rev = r2.json()["project"]["rev"]

    r3 = dev.patch(
        f"{ROOT}/projects/{pid}/estimates/{design_polish.id}",
        json=dict(rev=rev, key=f"tr3-{uid()}", parallel_track="design", priority=5),
    )
    assert r3.status_code == 200
    rev = r3.json()["project"]["rev"]

    # Create review link and simulate client selecting tracking + design_polish
    rev_res = dev.post(
        f"{ROOT}/projects/{pid}/review-sessions",
        json=dict(
            rev=rev,
            key=f"link-{uid()}",
            card_ids=[tracking.id, courier.id, design_polish.id],
            expires_in_days=7,
        ),
    ).json()
    rev = rev_res["rev"]
    guest = TestClient(app)
    ex = guest.post(
        f"{ROOT}/public/reviews/exchange", json=dict(token=rev_res["token"])
    ).json()
    guest.headers["Authorization"] = "Bearer " + ex["session"]

    # Select Order Tracking -> INR 18,000 + INR 3,000 = INR 21,000 (INR 1,000 overrun)
    ans1 = guest.post(
        f"{ROOT}/public/reviews/answer",
        json=dict(rev=rev, key=f"ans1-{uid()}", id=tracking.id, value="Include"),
    ).json()
    rev = ans1["rev"]
    est = dev.get(f"{ROOT}/projects/{pid}/estimates").json()
    assert est["budget"]["stated_budget_minor"] == 2000000
    assert est["budget"]["base_cost_minor"] == 1800000
    assert est["budget"]["revised_estimate_minor"] == 2100000
    assert est["budget"]["budget_overrun_minor"] == 100000
    assert est["budget"]["budget_difference_minor"] == 100000
    assert est["budget"]["within_budget"] is False
    # Never automatically mark revised price as agreed!
    assert est["budget"]["agreed_amount_minor"] is None
    assert est["budget"]["price_agreement_required"] is True

    # Also include courier (backend, prerequisite tracking -> 3 + 2 = 5 days) and design_polish (design, 4 days, included in base -> 0 extra INR)
    ans2 = guest.post(
        f"{ROOT}/public/reviews/answer",
        json=dict(rev=rev, key=f"ans2-{uid()}", id=courier.id, value="Include"),
    ).json()
    rev = ans2["rev"]
    ans3 = guest.post(
        f"{ROOT}/public/reviews/answer",
        json=dict(rev=rev, key=f"ans3-{uid()}", id=design_polish.id, value="Include"),
    ).json()
    rev = ans3["rev"]

    est_parallel = dev.get(f"{ROOT}/projects/{pid}/estimates").json()
    # Additive effort: 3 + 2 + 4 = 9 person-days
    assert est_parallel["timeline"]["total_person_days"] == 9.0
    # Parallel elapsed: max(backend=5.0, design=4.0) = 5.0 days (< 9.0!)
    assert est_parallel["timeline"]["estimated_elapsed_days"] == 5.0
    assert est_parallel["timeline"]["parallel_tracks"] == {"backend": 5.0, "design": 4.0}
    # Base-included feature contributed 0 cost -> 18,000 + 3,000 + 1,000 = 22,000
    assert est_parallel["budget"]["revised_estimate_minor"] == 2200000

    # Rejecting tracking hides follow-up courier and returns estimate to INR 18,000
    ans4 = guest.post(
        f"{ROOT}/public/reviews/answer",
        json=dict(rev=rev, key=f"ans4-{uid()}", id=tracking.id, value="Exclude"),
    ).json()
    rev = ans4["rev"]
    est_after_reject = dev.get(f"{ROOT}/projects/{pid}/estimates").json()
    assert est_after_reject["budget"]["revised_estimate_minor"] == 1800000
    assert est_after_reject["budget"]["budget_overrun_minor"] == 0
    assert est_after_reject["budget"]["budget_difference_minor"] == -200000
    assert est_after_reject["budget"]["within_budget"] is True


def test_ortools_cpsat_optimizer_feasible_and_infeasible_explanations():
    dev = TestClient(app)
    _register(dev, "opt@example.org")

    auth_card = Card(question="User accounts", kind="binary", price=200000, days=2)
    tracking_card = Card(
        question="Order tracking",
        kind="binary",
        price=300000,
        days=3,
        parent=auth_card.id,
        relation="Prerequisite",
    )
    loyalty_card = Card(question="Loyalty points", kind="binary", price=400000, days=4)
    analytics_card = Card(question="Analytics", kind="binary", price=150000, days=1)

    draft = Draft(
        title="Optimization Test",
        currency="INR",
        budget=2200000,  # INR 22,000
        base=1500000,  # INR 15,000 -> INR 7,000 headroom
        cards=[auth_card, tracking_card, loyalty_card, analytics_card],
    )
    p = dev.post(
        f"{ROOT}/projects",
        json=dict(rev=0, key=f"opt-create-{uid()}", draft=draft.model_dump()),
    ).json()
    pid = p["id"]

    # Feasible: mandatory tracking_card requires prerequisite auth_card (2k + 3k = 5k),
    # leaving 2k headroom -> analytics (1.5k, prio 4) fits while loyalty (4k) does not!
    opt = dev.post(
        f"{ROOT}/projects/{pid}/optimize",
        json=dict(
            max_budget_minor=2200000,
            mandatory_card_ids=[tracking_card.id],
            priorities={
                auth_card.id: 4,
                tracking_card.id: 5,
                loyalty_card.id: 5,
                analytics_card.id: 4,
            },
        ),
    )
    assert opt.status_code == 200
    data = opt.json()
    assert data["feasible"] is True
    assert data["solver"] == "ortools_cp_sat"
    assert data["advisory_only"] is True
    chosen_ids = {c["card_id"] for c in data["selected_cards"]}
    assert {auth_card.id, tracking_card.id, analytics_card.id} == chosen_ids
    assert data["estimated_cost_minor"] == 1500000 + 200000 + 300000 + 150000
    assert data["remaining_budget_minor"] == 50000

    # Infeasible: mandatory tracking_card + loyalty_card + prerequisite auth_card = 9k + 15k base = 24k > 22k!
    # Must explain the conflict instead of silently dropping mandatory features!
    infeas = dev.post(
        f"{ROOT}/projects/{pid}/optimize",
        json=dict(
            max_budget_minor=2200000,
            mandatory_card_ids=[tracking_card.id, loyalty_card.id],
        ),
    )
    assert infeas.status_code == 200
    idata = infeas.json()
    assert idata["feasible"] is False
    assert idata["selected_cards"] == []
    assert any("exceeds the budget limit" in msg for msg in idata["conflicts"])


# ---------------------------------------------------------------------------
# 4. Private Review Links: Expiry, Revocation, Resume, Undo, Duplicate Prevention, Isolation
# ---------------------------------------------------------------------------


def test_review_link_expiry_revocation_resume_undo_and_duplicate_prevention(
    isolated_env, monkeypatch
):
    dev = TestClient(app)
    _register(dev, "revowner@example.org")

    card_a = Card(question="Add order tracking?", kind="binary", price=300000, days=3)
    card_b = Card(question="Add SMS alerts?", kind="binary", price=100000, days=1)
    hidden_card = Card(question="Internal dev refactor?", kind="binary", price=500000, days=5)

    draft = Draft(
        title="Shop Scope",
        client="CONFIDENTIAL-CLIENT-NAME",
        currency="INR",
        budget=2000000,
        base=1800000,
        cards=[card_a, card_b, hidden_card],
    )
    proj = dev.post(
        f"{ROOT}/projects",
        json=dict(rev=0, key=f"c-{uid()}", draft=draft.model_dump()),
    ).json()
    pid = proj["id"]
    rev = proj["rev"]

    # Add an internal-only developer note thread BEFORE sharing review link
    internal_disc = dev.post(
        f"{ROOT}/projects/{pid}/discussions/threads",
        json=dict(
            rev=rev,
            key=f"int-{uid()}",
            title="Internal margin notes",
            message="SECRET-MARGIN-NOTE",
            internal_only=True,
        ),
    ).json()
    rev = internal_disc["project"]["rev"]

    # Create review with configurable expiry (2 hours) containing ONLY card_a & card_b
    sess_res = dev.post(
        f"{ROOT}/projects/{pid}/review-sessions",
        json=dict(
            rev=rev,
            key=f"rs-{uid()}",
            card_ids=[card_a.id, card_b.id],
            expires_in_hours=2,
        ),
    ).json()
    rev = sess_res["rev"]
    raw_token = sess_res["token"]

    # Ensure raw token is NOT stored in DB (only SHA-256 hash)
    conn = sqlite3.connect(isolated_env)
    links_dump = str(conn.execute("select id from links").fetchall())
    rs_dump = str(conn.execute("select token_hash from review_sessions").fetchall())
    conn.close()
    assert raw_token not in links_dump and raw_token not in rs_dump

    # Exchange token -> restricted payload must NOT expose hidden card, internal notes, or confidential client metadata
    guest = TestClient(app)
    ex = guest.post(f"{ROOT}/public/reviews/exchange", json=dict(token=raw_token))
    assert ex.status_code == 200
    assert "Internal dev refactor?" not in ex.text
    assert "SECRET-MARGIN-NOTE" not in ex.text
    assert "CONFIDENTIAL-CLIENT-NAME" not in ex.text
    guest.headers["Authorization"] = "Bearer " + ex.json()["session"]

    # Public discussion endpoint also excludes internal-only threads
    pub_disc = guest.get(f"{ROOT}/public/reviews/discussions").json()
    assert pub_disc["discussions"] == []

    # Answer card_a with idempotency key; replay exact same request -> no duplicate decision or double charge!
    idem_key = f"idem-answer-{uid()}"
    a1 = guest.post(
        f"{ROOT}/public/reviews/answer",
        json=dict(rev=rev, key=idem_key, id=card_a.id, value="Include"),
    )
    assert a1.status_code == 200
    assert a1.json()["state"]["total"] == 2100000
    a1_replay = guest.post(
        f"{ROOT}/public/reviews/answer",
        json=dict(rev=rev, key=idem_key, id=card_a.id, value="Include"),
    )
    assert a1_replay.status_code == 200
    assert a1_replay.json()["rev"] == a1.json()["rev"]
    assert a1_replay.json()["state"]["total"] == 2100000
    rev = a1.json()["rev"]

    # Resume incomplete review in a second browser session using the same active token
    resumed_guest = TestClient(app)
    ex2 = resumed_guest.post(
        f"{ROOT}/public/reviews/exchange", json=dict(token=raw_token)
    ).json()
    resumed_guest.headers["Authorization"] = "Bearer " + ex2["session"]
    resumed_state = resumed_guest.get(f"{ROOT}/public/reviews").json()
    assert resumed_state["draft"]["answers"][card_a.id] == "Include"
    assert resumed_state["submitted"] is False

    # Modify previous answer (Include -> Exclude) then Undo back to Include
    mod = resumed_guest.post(
        f"{ROOT}/public/reviews/answer",
        json=dict(rev=rev, key=f"mod-{uid()}", id=card_a.id, value="Exclude"),
    ).json()
    assert mod["state"]["total"] == 1800000
    rev = mod["rev"]

    undone = resumed_guest.post(
        f"{ROOT}/public/reviews/undo",
        json=dict(rev=rev, key=f"undo-{uid()}"),
    ).json()
    assert undone["draft"]["answers"][card_a.id] == "Include"
    assert undone["state"]["total"] == 2100000
    rev = undone["rev"]

    # Answer card_b and submit final responses
    ans_b = resumed_guest.post(
        f"{ROOT}/public/reviews/answer",
        json=dict(rev=rev, key=f"ansb-{uid()}", id=card_b.id, value="Exclude"),
    ).json()
    rev = ans_b["rev"]
    sub = resumed_guest.post(
        f"{ROOT}/public/reviews/submit",
        json=dict(rev=rev, key=f"sub-{uid()}"),
    ).json()
    assert sub["submitted"] is True
    rev = sub["rev"]

    # Verify normalized client_decisions audit log recorded the sequence without duplicates
    conn = sqlite3.connect(isolated_env)
    dec_count = conn.execute(
        "select count(*) from client_decisions where project_id=?", (pid,)
    ).fetchone()[0]
    conn.close()
    assert dec_count == 4  # Include, Exclude, Undo, Exclude(card_b)

    # Revoking link immediately blocks ALL existing guest sessions
    revoked = dev.post(
        f"{ROOT}/projects/{pid}/revoke", json=dict(rev=rev, key=f"revk-{uid()}")
    )
    assert revoked.status_code == 200
    rev = revoked.json()["rev"]
    assert guest.get(f"{ROOT}/public/reviews").status_code == 410
    assert resumed_guest.get(f"{ROOT}/public/reviews").status_code == 410

    # New link with 1-hour expiry -> advancing time by 2 hours causes 410 Gone
    rs2 = dev.post(
        f"{ROOT}/projects/{pid}/review-sessions",
        json=dict(rev=rev, key=f"rs2-{uid()}", card_ids=[card_a.id], expires_in_hours=1),
    ).json()
    now_ts = time.time()
    monkeypatch.setattr(time, "time", lambda: now_ts + 7200)
    assert (
        TestClient(app)
        .post(f"{ROOT}/public/reviews/exchange", json=dict(token=rs2["token"]))
        .status_code
        == 410
    )


# ---------------------------------------------------------------------------
# 5. Concurrent Updates (Optimistic 409 + Multi-threaded DB Serialization)
# ---------------------------------------------------------------------------


def test_concurrent_updates_optimistic_lock_and_thread_safety():
    dev = TestClient(app)
    _register(dev, "conc@example.org")
    created = _create_sample_project(dev)
    pid = created["project"]["id"]
    rev = created["project"]["rev"]
    cookie_val = dev.cookies.get("br")

    def worker(i: int):
        c = TestClient(app)
        c.cookies.set("br", cookie_val)
        return c.patch(
            f"{ROOT}/projects/{pid}",
            json=dict(rev=rev, key=f"conc-{i}-{uid()}", overview=f"Update {i}"),
        )

    with ThreadPoolExecutor(max_workers=5) as pool:
        responses = list(pool.map(worker, range(5)))

    statuses = [r.status_code for r in responses]
    # Exactly ONE writer wins at rev=0; the other 4 receive deterministic 409 Conflict with current view!
    assert statuses.count(200) == 1
    assert statuses.count(409) == 4
    for r in responses:
        if r.status_code == 409:
            body = r.json()
            assert body["retryable"] is True
            assert body["current"]["rev"] == rev + 1


# ---------------------------------------------------------------------------
# 6. Discussions, Meeting Proposals, Auto-Agenda & Provisional Outcomes
# ---------------------------------------------------------------------------


def test_discussions_meetings_agenda_and_provisional_outcome_confirmation():
    dev = TestClient(app)
    _register(dev, "collab@example.org")
    created = _create_sample_project(dev)
    pid = created["project"]["id"]
    rev = created["project"]["rev"]
    req_id = created["project"]["draft"]["items"][0]["id"]
    card_id = created["project"]["draft"]["cards"][0]["id"]

    # Create review link so client can join discussions & confirm outcomes
    rs = dev.post(
        f"{ROOT}/projects/{pid}/review-sessions",
        json=dict(rev=rev, key=f"rs-{uid()}", card_ids=[card_id]),
    ).json()
    rev = rs["rev"]
    guest = TestClient(app)
    ex = guest.post(f"{ROOT}/public/reviews/exchange", json=dict(token=rs["token"])).json()
    guest.headers["Authorization"] = "Bearer " + ex["session"]

    # Create requirement-anchored discussion
    disc = dev.post(
        f"{ROOT}/projects/{pid}/discussions/threads",
        json=dict(
            rev=rev,
            key=f"d1-{uid()}",
            requirement_id=req_id,
            title="Payment gateway choice",
            message="Do you prefer Razorpay or Stripe?",
            internal_only=False,
        ),
    ).json()
    did = disc["discussion"]["id"]
    rev = disc["project"]["rev"]

    # Client replies to shared discussion
    reply = guest.post(
        f"{ROOT}/public/reviews/discussions/{did}/messages",
        json=dict(rev=rev, key=f"d2-{uid()}", message="Razorpay with UPI support."),
    )
    assert reply.status_code == 200
    assert len(reply.json()["discussion"]["messages"]) == 2
    rev = reply.json()["review"]["rev"]

    # Auto-generate agenda from unresolved requirements, decisions, and open discussion
    agenda = dev.get(f"{ROOT}/projects/{pid}/meetings/agenda").json()["agenda"]
    assert any(a["category"] == "Unresolved requirement" for a in agenda)
    assert any(a["category"] == "Open discussion" for a in agenda)

    # Create meeting proposal with slots & auto-agenda
    mtg = dev.post(
        f"{ROOT}/projects/{pid}/meetings/proposals",
        json=dict(
            rev=rev,
            key=f"m1-{uid()}",
            title="Scope alignment call",
            discussion_id=did,
            timezone="Asia/Kolkata",
            proposed_slots=[
                dict(start_iso="2026-05-10T10:00:00+05:30", end_iso="2026-05-10T10:30:00+05:30", label="Morning slot"),
                dict(start_iso="2026-05-10T16:00:00+05:30", end_iso="2026-05-10T16:30:00+05:30", label="Afternoon slot"),
            ],
            include_auto_agenda=True,
        ),
    ).json()
    mid = mtg["meeting"]["id"]
    rev = mtg["project"]["rev"]
    assert len(mtg["meeting"]["proposed_slots"]) == 2
    assert len(mtg["meeting"]["agenda"]) >= 2

    # Record provisional meeting outcome -> MUST remain provisional and NOT add item to draft yet!
    items_before = len(dev.get(f"{ROOT}/projects/{pid}").json()["draft"]["items"])
    out = dev.post(
        f"{ROOT}/projects/{pid}/meetings/proposals/{mid}/outcome",
        json=dict(
            rev=rev,
            key=f"m2-{uid()}",
            outcome="Use Razorpay Standard Checkout with UPI enabled.",
        ),
    ).json()
    assert out["meeting"]["outcome_status"] == "provisional"
    assert len(dev.get(f"{ROOT}/projects/{pid}").json()["draft"]["items"]) == items_before
    rev = out["project"]["rev"]

    # Client confirms meeting outcome -> now BOTH parties confirmed -> outcome becomes confirmed & added to working draft
    conf = guest.post(
        f"{ROOT}/public/reviews/meetings/{mid}/outcome/confirm",
        json=dict(rev=rev, key=f"m3-{uid()}"),
    ).json()
    assert conf["meeting"]["outcome_status"] == "confirmed"
    assert conf["applied_to_draft"] is True
    assert len(dev.get(f"{ROOT}/projects/{pid}").json()["draft"]["items"]) == items_before + 1
    rev = conf["review"]["rev"]

    # Mark discussion thread resolved
    resolved = dev.post(
        f"{ROOT}/projects/{pid}/discussions/threads/{did}/resolve",
        json=dict(rev=rev, key=f"d3-{uid()}", resolved=True),
    ).json()
    assert resolved["discussion"]["status"] == "resolved"
    assert resolved["discussion"]["resolved_by"] == "collab@example.org"


# ---------------------------------------------------------------------------
# 7. Critical Conflict Blocking, Immutable Versions, Scope Changes (5 classes) & Delta Review
# ---------------------------------------------------------------------------


def test_critical_conflicts_immutable_versions_scope_changes_and_delta_review():
    dev = TestClient(app)
    _register(dev, "ver@example.org")

    pay_item = Item(
        title="Online payments",
        classification="Confirmed",
        section="Deliverables",
        verification="Source matched",
    )
    app_excl = Item(
        title="Mobile application",
        classification="Excluded",
        section="Deliverables",
        verification="Source matched",
    )
    photo_resp = Item(
        title="Client will provide product photos",
        classification="Confirmed",
        section="Responsibilities",
        verification="Source matched",
    )
    track_card = Card(
        question="Add order tracking?", kind="binary", price=300000, days=3
    )
    draft = Draft(
        title="Clothing Store v1",
        client="Maya",
        overview="Online clothing storefront",
        timeline="3 weeks",
        acceptance="Checkout and payments pass QA",
        currency="INR",
        budget=2000000,
        base=1800000,
        items=[pay_item, app_excl, photo_resp],
        cards=[track_card],
    )
    proj = dev.post(
        f"{ROOT}/projects",
        json=dict(rev=0, key=f"v-init-{uid()}", draft=draft.model_dump()),
    ).json()
    pid = proj["id"]
    rev = proj["rev"]

    # Share review link; client includes tracking (INR 21,000 -> INR 1,000 budget overrun!) and submits
    rs = dev.post(
        f"{ROOT}/projects/{pid}/review-sessions",
        json=dict(rev=rev, key=f"v-rs-{uid()}", card_ids=[track_card.id]),
    ).json()
    rev = rs["rev"]
    guest = TestClient(app)
    ex = guest.post(f"{ROOT}/public/reviews/exchange", json=dict(token=rs["token"])).json()
    guest.headers["Authorization"] = "Bearer " + ex["session"]
    rev = guest.post(
        f"{ROOT}/public/reviews/answer",
        json=dict(rev=rev, key=f"v-a1-{uid()}", id=track_card.id, value="Include"),
    ).json()["rev"]
    rev = guest.post(
        f"{ROOT}/public/reviews/submit",
        json=dict(rev=rev, key=f"v-s1-{uid()}"),
    ).json()["rev"]

    # CRITICAL CONFLICT BLOCKING: budget overrun without agreed amount blocks creating version!
    blocked = dev.post(
        f"{ROOT}/projects/{pid}/versions", json=dict(rev=rev, key=f"v-blk-{uid()}")
    )
    assert blocked.status_code == 409

    # Resolve conflict by setting agreed amount = INR 21,000? Wait: editing agreed invalidates active review!
    # Instead, developer records exclusion of tracking (within INR 20k budget) on the draft
    cur_draft = dev.get(f"{ROOT}/projects/{pid}").json()["draft"]
    cur_draft["answers"][track_card.id] = "Exclude"
    upd = dev.post(
        f"{ROOT}/projects/{pid}/edit",
        json=dict(rev=rev, key=f"v-ed-{uid()}", draft=cur_draft),
    )
    assert upd.status_code == 200
    rev = upd.json()["rev"]

    # Now create Version 1 -> succeeds and preserves complete immutable snapshot!
    v1_res = dev.post(
        f"{ROOT}/projects/{pid}/versions", json=dict(rev=rev, key=f"v-c1-{uid()}")
    )
    assert v1_res.status_code == 200
    rev = v1_res.json()["rev"]

    v1 = dev.get(f"{ROOT}/projects/{pid}/versions/1").json()
    assert v1["status"] == "Awaiting approvals"
    assert v1["timeline"] == "3 weeks"
    assert v1["acceptance_criteria"] == "Checkout and payments pass QA"
    assert len(v1["deliverables"]) == 1
    assert len(v1["exclusions"]) == 1
    assert len(v1["responsibilities"]) == 1
    assert v1["budget"]["revised_estimate_minor"] == 1800000

    # Two-party confirmation of Version 1 (developer + client)
    dev_c = dev.post(
        f"{ROOT}/projects/{pid}/versions/1/confirm",
        json=dict(rev=rev, key=f"v-dc1-{uid()}", version=1),
    )
    assert dev_c.status_code == 200
    rev = dev_c.json()["rev"]
    cli_c = guest.post(
        f"{ROOT}/public/reviews/versions/1/confirm",
        json=dict(rev=rev, key=f"v-cc1-{uid()}", version=1),
    )
    assert cli_c.status_code == 200
    rev = cli_c.json()["rev"]

    v1_confirmed = dev.get(f"{ROOT}/projects/{pid}/versions/1").json()
    assert v1_confirmed["status"] == "Confirmed"
    assert "Developer" in v1_confirmed["approvals"]
    assert "Client link" in v1_confirmed["approvals"]

    # Editing a confirmed project creates a new draft requiring fresh confirmation while V1 stays immutable!
    ed_after = dev.patch(
        f"{ROOT}/projects/{pid}",
        json=dict(rev=rev, key=f"v-after-{uid()}", timeline="4 weeks"),
    ).json()
    rev = ed_after["rev"]
    assert ed_after["status"] == "Draft"
    v1_still = dev.get(f"{ROOT}/projects/{pid}/versions/1").json()
    assert v1_still["status"] == "Confirmed"
    assert v1_still["timeline"] == "3 weeks"  # Immutable!

    # Scope change detection covering ALL 5 canonical classifications
    cases = [
        ("Online payments", "Already included"),
        ("Please add a mobile app.", "Previously excluded"),
        ("Add a loyalty rewards program.", "New requirement"),
        ("Change online payments to support EMI subscriptions.", "Modified requirement"),
        ("Can we clarify the hosting setup?", "Clarification required"),
    ]
    change_ids = []
    for text, expected_class in cases:
        sc = dev.post(
            f"{ROOT}/projects/{pid}/scope-changes/analyze",
            json=dict(rev=rev, key=f"sc-{uid()}", message=text, use_ai=False),
        )
        assert sc.status_code == 200, sc.text
        ch = sc.json()["change"]
        assert ch["classification"] == expected_class, f"{text} -> {ch}"
        rev = sc.json()["project"]["rev"]
        change_ids.append(ch["id"])

    # Generate a delta review session containing ONLY the 2 changed decisions (mobile app + loyalty)
    delta_ids = [change_ids[1], change_ids[2]]
    delta = dev.post(
        f"{ROOT}/projects/{pid}/reviews/delta",
        json=dict(
            rev=rev,
            key=f"delta-{uid()}",
            change_ids=delta_ids,
            days=5,
            prices_minor={delta_ids[0]: 1500000, delta_ids[1]: 400000},
            effort_days={delta_ids[0]: 10.0, delta_ids[1]: 3.0},
        ),
    )
    assert delta.status_code == 200, delta.text
    delta_data = delta.json()
    assert delta_data["is_delta_review"] is True
    assert len(delta_data["card_ids"]) == 2

    # Client opening the delta review link ONLY sees the 2 changed decision cards!
    delta_guest = TestClient(app)
    dex = delta_guest.post(
        f"{ROOT}/public/reviews/exchange", json=dict(token=delta_data["token"])
    ).json()
    assert len(dex["draft"]["cards"]) == 2
    assert all(c["group"] == "Scope change" for c in dex["draft"]["cards"])


# ---------------------------------------------------------------------------
# 8. Real-Time Dashboard Summary, Polling Fallback, SSE Catch-Up & Broker
# ---------------------------------------------------------------------------


def test_realtime_dashboard_polling_sse_and_private_brief_export():
    dev = TestClient(app)
    _register(dev, "rt@example.org")
    created = _create_sample_project(dev)
    pid = created["project"]["id"]
    rev = created["project"]["rev"]

    # Private copyable brief works WITHOUT creating any client review link
    exported = dev.get(f"{ROOT}/projects/{pid}/brief/export")
    assert exported.status_code == 200
    assert exported.json()["shared_with_client"] is False
    assert "# Clothing e-commerce shop" in exported.json()["markdown"]
    assert "Online payments" in exported.json()["checklist_text"]

    # Polling fallback with since_rev
    dash0 = dev.get(f"{ROOT}/projects/{pid}/dashboard?since_rev={rev}").json()
    assert dash0["changed"] is False
    assert dash0["summary"]["project_id"] == pid

    # Add binary feature card and share review link
    cur = dev.get(f"{ROOT}/projects/{pid}").json()["draft"]
    card = Card(question="Add order tracking?", kind="binary", price=300000, days=3)
    cur["cards"].append(card.model_dump())
    rev = dev.post(
        f"{ROOT}/projects/{pid}/requirements",
        json=dict(rev=rev, key=f"c-add-{uid()}", draft=cur),
    ).json()["rev"]
    rs = dev.post(
        f"{ROOT}/projects/{pid}/review-sessions",
        json=dict(rev=rev, key=f"rs-{uid()}", card_ids=[card.id]),
    ).json()
    rev = rs["rev"]
    before_answer_rev = rev

    # Client answers & submits -> dashboard updates immediately!
    guest = TestClient(app)
    ex = guest.post(f"{ROOT}/public/reviews/exchange", json=dict(token=rs["token"])).json()
    guest.headers["Authorization"] = "Bearer " + ex["session"]
    rev = guest.post(
        f"{ROOT}/public/reviews/answer",
        json=dict(rev=rev, key=f"rt-a-{uid()}", id=card.id, value="Include"),
    ).json()["rev"]
    rev = guest.post(
        f"{ROOT}/public/reviews/submit",
        json=dict(rev=rev, key=f"rt-s-{uid()}"),
    ).json()["rev"]

    # Polling with older since_rev sees changed=True and rich live dashboard summary
    polled = dev.get(f"{ROOT}/projects/{pid}/dashboard?since_rev={before_answer_rev}").json()
    assert polled["changed"] is True
    summary = polled["summary"]
    assert summary["review_completion_percentage"] == 100.0
    assert summary["review_submitted"] is True
    assert len(summary["accepted_features"]) == 1
    assert summary["budget"]["revised_estimate_minor"] == 2100000
    assert summary["timeline"]["total_person_days"] == 3.0
    assert len(summary["outstanding_conflicts"]) >= 1
    assert summary["readiness"]["total_applicable"] >= 1
    assert len(summary["recent_activity"]) >= 2

    # Authenticated SSE stream with Last-Event-ID reconnection catch-up (once=true)
    sse = dev.get(
        f"{ROOT}/projects/{pid}/events?once=true",
        headers={"Last-Event-ID": str(before_answer_rev)},
    )
    assert sse.status_code == 200
    assert "text/event-stream" in sse.headers["content-type"]
    assert f"id: {rev}" in sse.text
    assert "event: dashboard_snapshot" in sse.text
    assert '"review_completion_percentage": 100.0' in sse.text

    # Activity logs endpoint backed by normalized activity_logs table
    act = dev.get(f"{ROOT}/projects/{pid}/activity").json()
    assert len(act["activity"]) >= 2


# ---------------------------------------------------------------------------
# 9. Normalized Relational Schema Integrity, Cascade Delete & SQL Migration Audit
# ---------------------------------------------------------------------------


def test_normalized_tables_populated_cascade_delete_and_sql_migrations(isolated_env):
    dev = TestClient(app)
    _register(dev, "schema@example.org")
    created = _create_sample_project(dev)
    pid = created["project"]["id"]
    rev = created["project"]["rev"]

    # Exercise requirements CRUD (add, edit preserving historical evidence, delete suggestion)
    add_r = dev.post(
        f"{ROOT}/projects/{pid}/requirements/add",
        json=dict(
            rev=rev,
            key=f"req-add-{uid()}",
            title="GST invoice export",
            detail="Downloadable PDF invoice",
            classification="Suggested",
            section="Deliverables",
            priority=4,
            mandatory=False,
        ),
    )
    assert add_r.status_code == 200
    added_id = add_r.json()["requirement"]["id"]
    rev = add_r.json()["project"]["rev"]

    # Edit an original sourced item -> original evidence preserved in `previous` & requirement_evidence!
    orig_item = next(
        i for i in add_r.json()["project"]["draft"]["items"] if i["evidence"]
    )
    orig_quote = orig_item["evidence"]["quote"]
    patch_r = dev.patch(
        f"{ROOT}/projects/{pid}/requirements/{orig_item['id']}",
        json=dict(
            rev=rev,
            key=f"req-patch-{uid()}",
            title=orig_item["title"] + " (clarified)",
            priority=5,
            mandatory=True,
        ),
    )
    assert patch_r.status_code == 200
    assert patch_r.json()["requirement"]["previous"][0]["quote"] == orig_quote
    rev = patch_r.json()["project"]["rev"]

    # Delete the irrelevant suggestion
    del_r = dev.request(
        "DELETE",
        f"{ROOT}/projects/{pid}/requirements/{added_id}",
        json=dict(rev=rev, key=f"req-del-{uid()}"),
    )
    assert del_r.status_code == 200
    rev = del_r.json()["project"]["rev"]

    # Inspect normalized relational tables directly in SQLite
    conn = sqlite3.connect(isolated_env)
    assert conn.execute("select count(*) from project_members where project_id=?", (pid,)).fetchone()[0] == 1
    assert conn.execute("select count(*) from source_messages where project_id=?", (pid,)).fetchone()[0] == 1
    assert conn.execute("select count(*) from project_analyses where project_id=?", (pid,)).fetchone()[0] == 1
    assert conn.execute("select count(*) from requirements where project_id=?", (pid,)).fetchone()[0] >= 3
    assert conn.execute("select count(*) from requirement_evidence where project_id=?", (pid,)).fetchone()[0] >= 1
    assert conn.execute("select count(*) from review_cards where project_id=?", (pid,)).fetchone()[0] >= 1
    assert conn.execute("select count(*) from feature_estimates where project_id=?", (pid,)).fetchone()[0] >= 1
    assert conn.execute("select count(*) from activity_logs where project_id=?", (pid,)).fetchone()[0] >= 3
    assert conn.execute("select count(*) from idempotency_keys where project_id=?", (pid,)).fetchone()[0] >= 3
    conn.close()

    # Delete project -> verify foreign-key ON DELETE CASCADE removes all child records cleanly
    assert (
        dev.request(
            "DELETE", f"{ROOT}/projects/{pid}", json=dict(rev=rev, key=f"del-{uid()}")
        ).status_code
        == 200
    )
    conn = sqlite3.connect(isolated_env)
    for table in [
        "project_members",
        "source_messages",
        "project_analyses",
        "requirements",
        "requirement_evidence",
        "review_cards",
        "feature_estimates",
        "activity_logs",
        "idempotency_keys",
    ]:
        assert (
            conn.execute(
                f"select count(*) from {table} where project_id=?", (pid,)
            ).fetchone()[0]
            == 0
        ), f"Orphan rows left in {table}"
    conn.close()

    # Verify version-controlled Supabase SQL migrations exist and define all 18 entities + RLS policies
    mig_dir = pathlib.Path("supabase/migrations")
    sql_all = "\n".join(
        p.read_text(encoding="utf8") for p in sorted(mig_dir.glob("*.sql"))
    )
    expected_tables = [
        "profiles",
        "projects",
        "project_members",
        "source_messages",
        "project_analyses",
        "requirements",
        "requirement_evidence",
        "requirement_dependencies",
        "review_sessions",
        "review_cards",
        "client_decisions",
        "feature_estimates",
        "project_conflicts",
        "discussions",
        "discussion_messages",
        "meeting_proposals",
        "brief_versions",
        "scope_change_requests",
        "activity_logs",
    ]
    for tbl in expected_tables:
        assert f"public.{tbl}" in sql_all, f"Missing table public.{tbl} in SQL migrations"
    assert "enable row level security" in sql_all
    assert "create policy" in sql_all
    assert "prevent_confirmed_version_mutation" in sql_all
    assert "prevent_source_message_mutation" in sql_all


def test_security_controls_rate_limiting_origin_and_incompatible_conflict_blocking():
    dev = TestClient(app)
    _register(dev, "sec@example.org")

    # Disallowed Origin rejected with 403
    bad_origin = dev.post(
        f"{ROOT}/analyze",
        headers={"Origin": "https://evil.example.com"},
        json=dict(text="Build a website"),
    )
    assert bad_origin.status_code == 403

    # Non-JSON POST rejected with 415
    bad_ct = dev.post(
        f"{ROOT}/analyze",
        headers={"Content-Type": "text/plain"},
        content="Build a website",
    )
    assert bad_ct.status_code == 415

    # Incompatible features both included -> critical conflict blocks creating brief version
    opt_a = Card(question="Stripe Checkout", kind="binary", price=100000, days=1)
    opt_b = Card(
        question="Razorpay Checkout",
        kind="binary",
        price=100000,
        days=1,
        parent=opt_a.id,
        relation="Incompatible",
    )
    d = Draft(
        title="Conflict Test",
        currency="INR",
        budget=5000000,
        base=1000000,
        cards=[opt_a, opt_b],
    )
    proj = dev.post(
        f"{ROOT}/projects",
        json=dict(rev=0, key=f"sec-c-{uid()}", draft=d.model_dump()),
    ).json()
    pid, rev = proj["id"], proj["rev"]

    rs = dev.post(
        f"{ROOT}/projects/{pid}/review-sessions",
        json=dict(rev=rev, key=f"sec-rs-{uid()}", card_ids=[opt_a.id, opt_b.id]),
    ).json()
    rev = rs["rev"]
    guest = TestClient(app)
    ex = guest.post(f"{ROOT}/public/reviews/exchange", json=dict(token=rs["token"])).json()
    guest.headers["Authorization"] = "Bearer " + ex["session"]
    rev = guest.post(
        f"{ROOT}/public/reviews/answer",
        json=dict(rev=rev, key=f"sec-a1-{uid()}", id=opt_a.id, value="Include"),
    ).json()["rev"]
    rev = guest.post(
        f"{ROOT}/public/reviews/answer",
        json=dict(rev=rev, key=f"sec-a2-{uid()}", id=opt_b.id, value="Include"),
    ).json()["rev"]
    rev = guest.post(
        f"{ROOT}/public/reviews/submit",
        json=dict(rev=rev, key=f"sec-sub-{uid()}"),
    ).json()["rev"]

    # Version creation MUST be blocked because of incompatible features conflict
    assert (
        dev.post(
            f"{ROOT}/projects/{pid}/versions",
            json=dict(rev=rev, key=f"sec-ver-{uid()}"),
        ).status_code
        == 409
    )

    # Public review exchange rate limiting (20/min -> 21st returns 429 with Retry-After)
    hits.clear()
    anon = TestClient(app)
    for _ in range(20):
        r = anon.post(f"{ROOT}/public/reviews/exchange", json=dict(token="invalid-token"))
        assert r.status_code == 410
    throttled = anon.post(
        f"{ROOT}/public/reviews/exchange", json=dict(token="invalid-token")
    )
    assert throttled.status_code == 429
    assert throttled.headers.get("retry-after") == "60"



@pytest.mark.parametrize("op,status,code,expected", [
    ("register", 429, "over_email_send_rate_limit", "Too many attempts"),
    ("register", 200, None, "another tab"),
    ("login", 400, "email_not_confirmed", "Confirm your email"),
    ("register", 422, "weak_password", "stronger password"),
])
def test_auth_guidance(monkeypatch, op, status, code, expected):
    import httpx
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVER_SECRET", "test")
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: httpx.Response(status, json={"error_code": code}))
    response = TestClient(app).post(f"{ROOT}/auth/{op}", json={"email":"test@example.org", "password":"testpass123"})
    assert expected in response.json()["message"]
    assert "br" not in response.cookies
