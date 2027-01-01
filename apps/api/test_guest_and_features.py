"""Tests for simplified AI/rule feature generation, instant-share, and guest workspaces."""

import time

import pytest
from fastapi.testclient import TestClient

from .app import provider
from .app.domain import analyse
from .app.provider import Claim, FeatureSuggestion, Result
from .app.schemas import Analysis, Card, Draft, uid
from .main import app, hits

ROOT = "/api/v1"


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    hits.clear()
    for key in ["GROQ_API_KEY", "DATABASE_URL", "SUPABASE_URL", "SUPABASE_SERVER_SECRET"]:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("DB_PATH", str(tmp_path / "guest_test.db"))


def test_ecommerce_feature_generation_and_exclusions():
    text = (
        "I need an e-commerce website where customers can browse products, "
        "add items to their cart, make payments and track their orders."
    )
    d = analyse(Analysis(text=text))
    assert d.title == "E-commerce Website"

    binary = [c for c in d.cards if c.kind == "binary"]
    explicit = [c for c in binary if c.source_type == "explicit"]
    recommended = [c for c in binary if c.source_type == "recommended"]

    explicit_titles = {c.question for c in explicit}
    recommended_titles = {c.question for c in recommended}

    assert {"Product catalogue", "Shopping cart", "Online payments", "Order tracking"}.issubset(
        explicit_titles
    )
    assert {"User authentication", "Admin dashboard"}.issubset(recommended_titles)
    assert all(c.selected is True for c in explicit)
    assert all(c.selected is False for c in recommended)

    # Exclusions must never appear as selected or recommended feature cards
    excl = analyse(
        Analysis(
            text="I need a clothing e-commerce website with online payments. Don't include a mobile application."
        )
    )
    assert not any("mobile" in c.question.lower() for c in excl.cards if c.kind == "binary")


def test_groq_feature_generation_and_title(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake-groq-key")

    async def fake_extract(text, model):
        return (
            Result(
                project_title="Boutique Storefront",
                claims=[
                    Claim(
                        title="online payments",
                        quote="make payments",
                        classification="Confirmed",
                        question=None,
                    )
                ],
                features=[
                    FeatureSuggestion(
                        title="Product catalogue",
                        description="Customers can browse available products.",
                        category="Storefront",
                        source_type="explicit",
                        source_quote="browse products",
                    ),
                    FeatureSuggestion(
                        title="User authentication",
                        description="Customers can create personal accounts.",
                        category="Accounts",
                        source_type="recommended",
                        source_quote=None,
                    ),
                    FeatureSuggestion(
                        title="Mobile application",
                        description="Should be blocked if excluded.",
                        category="Mobile",
                        source_type="recommended",
                        source_quote=None,
                    ),
                ],
            ),
            150,
        )

    monkeypatch.setattr(provider, "extract", fake_extract)
    c = TestClient(app)
    res = c.post(
        f"{ROOT}/analyze",
        json=dict(
            text="I need a store to browse products and make payments. Don't include a mobile application."
        ),
    )
    assert res.status_code == 200
    data = res.json()
    assert data["mode"] == "Assisted analysis"
    assert data["title"] == "Boutique Storefront"
    binary = [card for card in data["cards"] if card["kind"] == "binary"]
    titles = [card["question"] for card in binary]
    assert "Product catalogue" in titles
    assert "User authentication" in titles
    assert "Mobile application" not in titles
    explicit_card = next(card for card in binary if card["question"] == "Product catalogue")
    rec_card = next(card for card in binary if card["question"] == "User authentication")
    assert explicit_card["selected"] is True
    assert rec_card["selected"] is False


def test_guest_workspace_instant_share_dashboard_isolation_and_claim(monkeypatch):
    guest_dev = TestClient(app)
    other_guest = TestClient(app)
    client_reviewer = TestClient(app)

    # Unauthenticated cannot access projects before starting guest session
    assert guest_dev.get(f"{ROOT}/projects").status_code == 401

    # 1. Start guest workspace (HttpOnly br_guest cookie)
    gs = guest_dev.post(f"{ROOT}/guest/session", json={})
    assert gs.status_code == 200
    assert gs.json()["guest"] is True
    assert "br_guest" in guest_dev.cookies

    me = guest_dev.get(f"{ROOT}/me").json()
    assert me["email"] == ""
    assert me["guest"] is True
    assert me["storage"] == "sqlite"

    # 2. Analyze message -> create 12 binary cards (verifies >10 support for "3 of 12")
    cards = [
        Card(
            question=f"Feature {i}",
            reason=f"Allows capability {i}.",
            kind="binary",
            source_type="explicit",
            selected=True,
        )
        for i in range(1, 13)
    ]
    draft = Draft(title="Twelve Feature App", cards=cards, base=1000000, budget=2000000)

    # 3. Instant-share creates project, saves features, and returns review token in 1 call
    shared = guest_dev.post(
        f"{ROOT}/projects/instant-share",
        json=dict(
            key=f"share-{uid()}",
            draft=draft.model_dump(),
            card_ids=[c.id for c in cards],
            days=7,
        ),
    )
    assert shared.status_code == 200, shared.text
    sdata = shared.json()
    pid = sdata["project"]["id"]
    token = sdata["token"]
    assert sdata["project"]["guest"] is True
    assert sdata["dashboard"]["total_features"] == 12
    assert sdata["dashboard"]["pending_count"] == 12

    # Separate guest session cannot view or mutate Guest 1's project
    assert other_guest.post(f"{ROOT}/guest/session", json={}).status_code == 200
    assert other_guest.get(f"{ROOT}/projects/{pid}").status_code == 403
    assert other_guest.get(f"{ROOT}/projects/{pid}/dashboard").status_code == 403

    # 4. Client opens shared link without account and swipes
    ex = client_reviewer.post(f"{ROOT}/public/reviews/exchange", json=dict(token=token))
    assert ex.status_code == 200
    ex_json = ex.json()
    assert len(ex_json["draft"]["cards"]) == 12
    client_reviewer.headers["Authorization"] = "Bearer " + ex_json["session"]

    # Client review Bearer token MUST NOT grant developer access to project workspace
    assert client_reviewer.get(f"{ROOT}/projects/{pid}").status_code == 401

    rev = ex_json["rev"]
    for idx in range(3):
        ans = client_reviewer.post(
            f"{ROOT}/public/reviews/answer",
            json=dict(
                rev=rev,
                key=f"ans-{idx}-{uid()}",
                id=cards[idx].id,
                value="Include" if idx < 2 else "Exclude",
            ),
        )
        assert ans.status_code == 200
        rev = ans.json()["rev"]

    # Live dashboard reflects exact counts (2 accepted, 1 rejected, 9 pending, 25%)
    dash = guest_dev.get(f"{ROOT}/projects/{pid}/dashboard").json()["summary"]
    assert dash["total_features"] == 12
    assert dash["accepted_count"] == 2
    assert dash["rejected_count"] == 1
    assert dash["pending_count"] == 9
    assert dash["review_completion_percentage"] == 25.0
    assert dash["review_submitted"] is False

    # Client undo synchronizes back to dashboard
    undone = client_reviewer.post(
        f"{ROOT}/public/reviews/undo",
        json=dict(rev=rev, key=f"undo-{uid()}"),
    )
    assert undone.status_code == 200
    rev = undone.json()["rev"]
    dash_after_undo = guest_dev.get(f"{ROOT}/projects/{pid}/dashboard").json()["summary"]
    assert dash_after_undo["rejected_count"] == 0
    assert dash_after_undo["pending_count"] == 10

    # 5. Guest optionally registers -> guest project is converted seamlessly without losing data or review link!
    reg = guest_dev.post(
        f"{ROOT}/auth/register",
        json=dict(email="converted@example.org", password="StrongPass123!"),
    )
    assert reg.status_code == 200
    assert pid in reg.json()["claimed_project_ids"]

    persisted = guest_dev.get(f"{ROOT}/projects/{pid}")
    assert persisted.status_code == 200
    pdata = persisted.json()
    assert pdata["guest"] is False
    assert pdata["dashboard"]["accepted_count"] == 2

    # Active client review link keeps working uninterrupted after developer registration!
    still_ok = client_reviewer.get(f"{ROOT}/public/reviews")
    assert still_ok.status_code == 200
    assert still_ok.json()["draft"]["answers"][cards[0].id] == "Include"

    # 6. Test regenerate endpoint preserves custom cards
    regen_target = guest_dev.post(
        f"{ROOT}/projects/from-message",
        json=dict(
            text="I need an e-commerce website with online payments.",
            key=f"regen-init-{uid()}",
        ),
    )
    if regen_target.status_code == 200:
        rp = regen_target.json()["project"]
        r_rev = rp["rev"]
        rp["draft"]["cards"].append(
            Card(
                question="Custom Loyalty Card",
                reason="Reward repeat shoppers.",
                kind="binary",
                source_type="custom",
                selected=True,
            ).model_dump()
        )
        ed = guest_dev.post(
            f"{ROOT}/projects/{rp['id']}/requirements",
            json=dict(rev=r_rev, key=f"ed-{uid()}", draft=rp["draft"]),
        )
        assert ed.status_code == 200
        regen = guest_dev.post(
            f"{ROOT}/projects/{rp['id']}/regenerate",
            json=dict(rev=ed.json()["rev"], key=f"regen-{uid()}"),
        )
        assert regen.status_code == 200
        assert any(
            c["question"] == "Custom Loyalty Card"
            for c in regen.json()["draft"]["cards"]
        )

    # 7. Test guest expiry cleanup on a fresh guest session
    exp_guest = TestClient(app)
    assert exp_guest.post(f"{ROOT}/guest/session", json={}).status_code == 200
    now_ts = time.time()
    monkeypatch.setattr(time, "time", lambda: now_ts + 8 * 86400)
    assert exp_guest.get(f"{ROOT}/projects").status_code == 401
