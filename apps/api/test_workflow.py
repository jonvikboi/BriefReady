import pytest
from fastapi import HTTPException

from .app.domain import analyse, calculate
from .app.budget import compute_budget_breakdown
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
        public_version = view(p, True)["versions"][0]
        assert set(public_version) == {"number", "title", "date", "status", "approvals", "rows", "diff"}
        assert "Don't include a mobile application." not in str(public_version)
        act("confirm", version=1)
        with pytest.raises(HTTPException):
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
        from .app.services import create_delta_review_for_changes

        change = p["changes"][-1]["id"]
        _, ids = create_delta_review_for_changes(db, p, [change], prices_minor={change: 10000})
        assert "Don't include" not in str(view(p, True))
        act("answer", True, id=ids[0], value="Include")
        assert any("contradicts exclusion" in msg for msg in view(p)["state"]["conflicts"])
        assert p["versions"][-1]["status"] == "Confirmed"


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


def test_unpriced_extra_cannot_prove_affordability():
    card = Card(question="Tracking?", kind="binary")
    d = Draft(cards=[card], base=1800000, budget=2000000, answers={card.id:"Include"})
    costs = compute_budget_breakdown(d, calculate(d))
    assert costs["within_budget"] is None and costs["budget_difference_minor"] is None
    assert not costs["estimate_complete"]


def test_negation_and_manual():
    d = analyse(Analysis(text="Build a website. No website. Budget 20k."))
    assert d.budget is None and calculate(d)["conflicts"]
    assert not analyse(Analysis(text="Build a website", manual=True)).items
    d = analyse(Analysis(text="If we have money left, add payments."))
    assert d.items[0].classification == "Unclear"
    assert d.items[0].evidence.quote.startswith("If")


def test_budget_context_and_ambiguity():
    for text in ("Budget undecided. Hosting costs ₹800.", "If the budget is ₹500, add login.",
                 "Budget ₹2,0,000", "Budget 20k"):
        draft = analyse(Analysis(text=text))
        assert draft.budget is None
        assert any(i.classification == "Unclear" for i in draft.items)
    assert analyse(Analysis(text="Budget ₹1,25,000.50")).budget == 12500050


def test_reopening_parent_clears_hidden_cost_and_preview_preserves_draft(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DB_PATH", str(tmp_path / "followup.db"))
    parent = Card(question="Tracking?", kind="binary", price=300000, item="tracking")
    child = Card(question="Courier?", kind="binary", parent=parent.id, price=50000)
    draft = Draft(cards=[child, parent], base=1800000, answers={parent.id:"Include", child.id:"Include"})
    original = draft.model_copy(deep=True)
    assert select(draft, [parent.id]).base == 1800000
    assert draft == original
    p = new(draft, "owner")
    with transaction() as db:
        save(db, p)
        mutate(db, p, "reviews", Action(rev=0, key=uid(), ids=[parent.id]))
        mutate(db, p, "answer", Action(rev=1, key=uid(), id=parent.id, value="Include"), True)
        assert view(p)["state"]["total"] == view(p, True)["state"]["total"] == 2100000
        assert child.id in view(p)["state"]["pending"]
        assert "Courier?" not in str(view(p, True))
