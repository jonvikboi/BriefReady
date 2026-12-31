import time

import pytest
from fastapi.testclient import TestClient

from .app.domain import analyse, calculate
from .app.provider import Claim, Result, verify
from .app.schemas import Action, Analysis, Card, Draft
from .app.services import respond, select
from .main import app, hits


@pytest.fixture(autouse=True)
def local(tmp_path, monkeypatch):
    hits.clear()
    for key in ["GROQ_API_KEY", "DATABASE_URL", "SUPABASE_URL"]:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))


def test_meaning():
    d = analyse(Analysis(text="Build a modern website quickly"))
    assert [(i.title, i.classification) for i in d.items] == [
        ("Modern", "Unclear"),
        ("Website", "Confirmed"),
        ("Quickly", "Unclear"),
    ]
    assert d.base is None and d.budget is None
    t = "😀 We don't need online payments.\r\nIf we have money left, add payments. Add payments."
    d = analyse(Analysis(text=t))
    assert [i.classification for i in d.items] == ["Excluded", "Unclear", "Confirmed"]
    assert all(
        i.evidence.quote == t[i.evidence.start : i.evidence.end] for i in d.items
    )
    assert d.items[-1].evidence.start == t.rindex("payments")
    verify(
        d,
        Result(
            claims=[
                Claim(
                    title="Tracking",
                    quote="not here",
                    classification="Confirmed",
                    question=None,
                )
            ]
        ),
    )
    assert len(d.items) == 3 and d.warnings


def test_graph():
    a = Card(question="Payments?", kind="binary", price=300000)
    b = Card(question="Provider?", kind="binary", parent=a.id, price=100000)
    d = Draft(cards=[a, b], base=1800000, budget=2000000)

    def answer(c, v):
        respond(d, Action(rev=0, key="test-key", id=c.id, value=v))

    answer(a, "Include")
    answer(a, "Include")
    assert calculate(d)["over"] == 100000
    answer(b, "Include")
    assert calculate(d)["total"] == 2200000
    answer(a, "Exclude")
    assert calculate(d)["total"] == d.base
    answer(a, "Include")
    assert b.id in calculate(d)["pending"]
    a.parent = b.id
    with pytest.raises(ValueError):
        calculate(d)


def test_limits():
    d = analyse(
        Analysis(text="\n".join(f"Need custom function {x}" for x in range(58)))
    )
    assert len(d.cards) >= 58
    with pytest.raises(Exception, match="ten questions"):
        select(d, [c.id for c in d.cards])
    c = TestClient(app)
    for _ in range(20):
        assert c.post("/api/v1/analyze", json={"text": "website"}).status_code == 200
    assert c.post("/api/v1/analyze", json={"text": "website"}).status_code == 429


def test_review(monkeypatch):
    root = "/api/v1"
    owner, other, guest = [TestClient(app) for _ in range(3)]
    for c, name in [(owner, "owner"), (other, "other")]:
        assert c.post(
            root + "/auth/register",
            json=dict(email=name + "@example.org", password="password9"),
        ).is_success
    card = Card(question="Tracking?", kind="binary", price=300000)
    d = Draft(
        cards=[card, Card(question="Internal?")],
        base=1800000,
        budget=2000000,
        client="secret",
    )

    def action(rev, **kwargs):
        return dict(rev=rev, key="request-" + str(rev), **kwargs)

    p = owner.post(root + "/projects", json=action(0, draft=d.model_dump())).json()
    path = root + "/projects/" + p["id"]
    assert other.get(path).status_code == 403
    assert guest.get(path).status_code == 401
    r = owner.post(path + "/reviews", json=action(0, ids=[card.id])).json()
    public = root + "/public/reviews"
    exchange = guest.post(public + "/exchange", json=dict(token=r["token"]))
    assert "Internal?" not in exchange.text and "secret" not in exchange.text
    guest.headers["Authorization"] = "Bearer " + exchange.json()["session"]
    for _ in range(2):
        reply = guest.post(
            public + "/answer", json=action(1, id=card.id, value="Include")
        ).json()
        assert reply["rev"] == 2 and reply["state"]["total"] == 2100000
    assert (
        guest.post(public + "/undo", json=dict(rev=1, key="different")).status_code
        == 409
    )
    d.base += 1
    assert owner.post(
        path + "/estimates", json=action(2, draft=d.model_dump())
    ).is_success
    assert guest.get(public).json()["stale"]
    assert guest.post(public + "/submit", json=action(3)).status_code == 403
    assert owner.post(path + "/revoke", json=action(3)).is_success
    assert guest.get(public).status_code == 410
    r = owner.post(path + "/reviews", json=action(4, ids=[card.id])).json()
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now + 8 * 86400)
    assert (
        guest.post(public + "/exchange", json=dict(token=r["token"])).status_code == 410
    )


def test_provider_outage(monkeypatch):
    from .app import provider

    monkeypatch.setenv("GROQ_API_KEY", "fake")

    async def malformed(*args):
        return Result.model_validate_json("{"), 0

    monkeypatch.setattr(provider, "extract", malformed)
    d = TestClient(app).post("/api/v1/analyze", json={"text": "Build a website"}).json()
    assert d["mode"] == "Limited analysis" and d["warnings"]


def test_guest_workspace_isolation():
    first, second = TestClient(app), TestClient(app)
    def guest(c):
        return c.post("/api/v1/auth/guest", json={}).json()["email"]

    identity = guest(first)
    assert identity == guest(first) != guest(second)
    assert first.post("/api/v1/auth/register", json={
        "email":identity, "password":"password9"
    }).status_code == 403
    result = first.post("/api/v1/projects", json={
        "key":"guest-create", "rev":0, "draft":Draft().model_dump()
    })
    path = "/api/v1/projects/" + result.json()["id"]
    assert first.get(path).status_code == 200
    assert second.get(path).status_code == 403
    assert second.get("/api/v1/projects").json() == []
    assert first.post("/api/v1/auth/logout", json={"email":identity}).is_success
    assert first.get(path).status_code == 401
