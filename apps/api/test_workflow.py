import pytest
from fastapi import HTTPException

from .app.domain import analyse, calculate
from .app.schemas import Action, Analysis, Card, Draft, uid
from .app.services import mutate, new, select, view
from .app.storage import save, transaction


def test_versions_and_private_discussion(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DB_PATH", str(tmp_path / "versions.db"))
    d = analyse(Analysis(text="Don't include a mobile application."))
    d.cards = [Card(question="Add tracking?", price=300000, days=3, kind="binary")]
    d.base = 1800000
    d.budget = 2000000
    p = new(d, "owner")
    with transaction() as db:
        save(db, p)

        def act(op, public=False, **fields):
            return mutate(db, p, op, Action(rev=p["rev"], key=uid(), **fields), public)

        act("message", value="private")
        act("reviews", ids=[d.cards[0].id])
        assert view(p, True)["threads"] == []
        act("answer", True, id=d.cards[0].id, value="Include")
        act("submit", True)
        with pytest.raises(HTTPException):
            act("versions")
        d.answers[d.cards[0].id] = "Exclude"
        act("edit", draft=d)
        act("outcome", value="Provide export")
        assert len(p["draft"]["items"]) == 1
        act("acceptOutcome", True, id=p["threads"][-1]["id"])
        assert len(p["draft"]["items"]) == 2
        act("versions")
        act("confirm", version=1)
        draft = Draft(**p["draft"])
        draft.timeline = "By 20 May"
        act("edit", draft=draft)
        with pytest.raises(HTTPException):
            act("confirm", True, version=1)
        act("versions")
        act("confirm", True, version=2)
        act("confirm", version=2)
        assert p["versions"][-1]["status"] == "Confirmed"
        act("changes", value="Please add a mobile app.")
        assert p["changes"][-1]["prior"] == "Don't include a mobile application."
        act("merge", id=p["changes"][-1]["id"])
        assert p["versions"][-1]["status"] == "Confirmed"
        assert len(p["draft"]["items"]) == 3
        assert p["draft"]["items"][-1]["classification"] == "Suggested"


def test_cost_and_dependencies():
    a = Card(question="Basic", kind="binary", price=2200)
    b = Card(question="Other", kind="binary", relation="Alternative", parent=a.id)
    c = Card(question="Base", kind="binary", price=5000, included=True)
    d = Draft(
        base=1000,
        cards=[a, b, c],
        answers={a.id: "Include", b.id: "Include", c.id: "Include"},
    )
    state = calculate(d)
    assert (
        state["total"] == 3200 and state["unknown"] == ["Other"] and state["conflicts"]
    )
    assert select(d, [c.id]).base is None
    d.answers[b.id] = "Exclude"
    assert select(d, [c.id]).base == 3200
    assert calculate(Draft(cards=[a], answers={a.id: "Include"}))["total"] is None


def test_negation_and_manual():
    d = analyse(Analysis(text="Build a website. No website. Budget 20k."))
    assert d.budget is None and calculate(d)["conflicts"]
    assert not analyse(Analysis(text="Build a website", manual=True)).items
    d = analyse(Analysis(text="If we have money left, add payments."))
    assert d.items[0].classification == "Unclear"
    assert d.items[0].evidence.quote.startswith("If")
