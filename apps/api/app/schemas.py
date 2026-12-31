from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


def uid():
    return uuid4().hex


Money = Annotated[int, Field(ge=0, le=10**14)]


class Base(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=16000, allow_inf_nan=False)


class Source(Base):
    id: str = Field(default_factory=uid)
    text: str
    date: str


class Evidence(Base):
    message: str
    quote: str
    start: int
    end: int


class Item(Base):
    id: str = Field(default_factory=uid)
    title: str = Field(min_length=1, max_length=500)
    detail: str = ""
    origin: str = "Developer entry"
    classification: Literal[
        "Confirmed", "Unclear", "Missing", "Suggested", "Excluded"
    ] = "Suggested"
    section: Literal[
        "Deliverables",
        "Responsibilities",
        "Dates",
        "Acceptance criteria",
        "Budget",
        "Context",
    ] = "Deliverables"
    verification: Literal["Source matched", "Needs review", "Human verified"] = (
        "Needs review"
    )
    evidence: Evidence | None = None
    previous: list[Evidence] = []
    done: bool = False


class Card(Base):
    id: str = Field(default_factory=uid)
    question: str = Field(min_length=1, max_length=600)
    reason: str = ""
    group: str = "Scope"
    item: str = ""
    kind: Literal["binary", "text", "date", "amount", "url", "radio", "checkbox"] = (
        "text"
    )
    options: list[str] = []
    price: Money | None = None
    days: float = Field(default=0, ge=0, le=10000)
    included: bool = False
    parent: str = ""
    relation: Literal["Prerequisite", "Follow-up", "Alternative", "Incompatible"] = (
        "Follow-up"
    )


class Draft(Base):
    title: str = Field(default="Untitled project", min_length=1, max_length=200)
    client: str = ""
    overview: str = ""
    timeline: str = ""
    acceptance: str = ""
    currency: Literal["INR", "USD", "EUR", "GBP"] = "INR"
    budget: Money | None = None
    base: Money | None = None
    agreed: Money | None = None
    sources: list[Source] = []
    items: list[Item] = Field(default=[], max_length=500)
    cards: list[Card] = Field(default=[], max_length=500)
    answers: dict[str, str] = {}
    mode: str = "Manual"
    model: str = ""
    warnings: list[str] = []


class Analysis(Base):
    text: str = Field(min_length=1, max_length=12000)
    manual: bool = False
    title: str = "Untitled project"
    client: str = ""


class Action(Base):
    rev: int
    key: str = Field(min_length=8, max_length=100)
    draft: Draft | None = None
    ids: list[str] = []
    id: str = ""
    value: str = ""
    days: int = Field(default=7, ge=1, le=90)
    version: int = 0


class Auth(Base):
    email: str = Field(max_length=254)
    password: str = ""
    code: str = ""


class Link(Base):
    token: str
