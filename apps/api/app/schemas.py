from typing import Annotated, Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


def uid():
    return uuid4().hex


Money = Annotated[int, Field(ge=0, le=10**14)]
Currency = Literal["INR", "USD", "EUR", "GBP"]
MemberRole = Literal["owner", "editor", "viewer"]
ScopeChangeClassification = Literal[
    "Already included",
    "Previously excluded",
    "New requirement",
    "Modified requirement",
    "Clarification required",
]


class Base(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=16000, allow_inf_nan=False)


# ---------------------------------------------------------------------------
# Existing core schemas (preserved verbatim for full frontend/contract compat)
# ---------------------------------------------------------------------------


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
    source_type: Literal["explicit", "recommended", "clarification", "custom"] = "custom"
    selected: bool = False


class Draft(Base):
    title: str = Field(default="Untitled project", min_length=1, max_length=200)
    client: str = ""
    overview: str = ""
    timeline: str = ""
    acceptance: str = ""
    currency: Currency = "INR"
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


# ---------------------------------------------------------------------------
# Extended backend schemas for profiles, RBAC, estimates, collaboration,
# versioning, scope changes, realtime dashboard summaries & CP-SAT optimizer
# ---------------------------------------------------------------------------


class ProfileOut(Base):
    id: str
    email: str
    full_name: str = ""
    organization: str = ""
    role: str = "developer"
    timezone: str = "UTC"
    default_currency: Currency = "INR"
    bio: str = ""
    remote_auth: bool = False
    created_at: str = ""
    updated_at: str = ""


class ProfileUpdate(Base):
    full_name: str | None = Field(default=None, max_length=120)
    organization: str | None = Field(default=None, max_length=160)
    timezone: str | None = Field(default=None, max_length=80)
    default_currency: Currency | None = None
    bio: str | None = Field(default=None, max_length=1000)


class MemberInviteRequest(Base):
    email: str = Field(min_length=3, max_length=254)
    role: Literal["editor", "viewer"] = "editor"


class MemberRoleUpdate(Base):
    role: Literal["editor", "viewer"]


class ProjectMemberOut(Base):
    id: str
    project_id: str
    email: str
    role: MemberRole
    invited_by: str = ""
    created_at: str = ""


class ProjectFromMessageRequest(Base):
    text: str = Field(min_length=1, max_length=12000)
    title: str = Field(default="Untitled project", min_length=1, max_length=200)
    client: str = Field(default="", max_length=200)
    manual: bool = False
    key: str = Field(default_factory=uid, min_length=8, max_length=100)
    currency: Currency | None = None
    base_estimate_minor: Money | None = None
    stated_budget_minor: Money | None = None


class ProjectMetadataPatch(Base):
    rev: int = Field(ge=0)
    key: str = Field(min_length=8, max_length=100)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    client: str | None = Field(default=None, max_length=200)
    overview: str | None = None
    timeline: str | None = None
    acceptance: str | None = None
    currency: Currency | None = None
    budget: Money | None = None
    base: Money | None = None
    agreed: Money | None = None
    clear_budget: bool = False
    clear_base: bool = False
    clear_agreed: bool = False


class RequirementCreateRequest(Base):
    rev: int = Field(ge=0)
    key: str = Field(min_length=8, max_length=100)
    title: str = Field(min_length=1, max_length=500)
    detail: str = ""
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
    priority: int = Field(default=3, ge=1, le=5)
    mandatory: bool = False


class RequirementPatchRequest(Base):
    rev: int = Field(ge=0)
    key: str = Field(min_length=8, max_length=100)
    title: str | None = Field(default=None, min_length=1, max_length=500)
    detail: str | None = None
    classification: Literal[
        "Confirmed", "Unclear", "Missing", "Suggested", "Excluded"
    ] | None = None
    section: Literal[
        "Deliverables",
        "Responsibilities",
        "Dates",
        "Acceptance criteria",
        "Budget",
        "Context",
    ] | None = None
    done: bool | None = None
    priority: int | None = Field(default=None, ge=1, le=5)
    mandatory: bool | None = None


class RequirementDeleteRequest(Base):
    rev: int = Field(ge=0)
    key: str = Field(min_length=8, max_length=100)


class FeatureEstimatePatchRequest(Base):
    rev: int = Field(ge=0)
    key: str = Field(min_length=8, max_length=100)
    additional_cost_minor: Money | None = None
    clear_cost: bool = False
    effort_person_days: float | None = Field(default=None, ge=0, le=10000)
    parallel_track: str | None = Field(default=None, min_length=1, max_length=80)
    included_in_base: bool | None = None
    priority: int | None = Field(default=None, ge=1, le=5)
    mandatory: bool | None = None


class ReviewSessionCreateRequest(Base):
    rev: int = Field(ge=0)
    key: str = Field(min_length=8, max_length=100)
    card_ids: list[str] = Field(min_length=1, max_length=25)
    expires_in_days: int | None = Field(default=None, ge=1, le=90)
    expires_in_hours: int | None = Field(default=None, ge=1, le=2160)


class InstantShareRequest(Base):
    key: str = Field(default_factory=uid, min_length=8, max_length=100)
    draft: Draft
    card_ids: list[str] = Field(min_length=1, max_length=25)
    days: int = Field(default=7, ge=1, le=90)


class DiscussionCreateRequest(Base):
    rev: int = Field(ge=0)
    key: str = Field(min_length=8, max_length=100)
    requirement_id: str = ""
    title: str = Field(default="", max_length=300)
    message: str = Field(min_length=1, max_length=4000)
    internal_only: bool = False


class DiscussionMessageRequest(Base):
    rev: int = Field(ge=0)
    key: str = Field(min_length=8, max_length=100)
    message: str = Field(min_length=1, max_length=4000)


class DiscussionResolveRequest(Base):
    rev: int = Field(ge=0)
    key: str = Field(min_length=8, max_length=100)
    resolved: bool = True


class MeetingSlot(Base):
    start_iso: str = Field(min_length=10, max_length=64)
    end_iso: str = Field(default="", max_length=64)
    label: str = Field(default="", max_length=200)


class MeetingProposalCreateRequest(Base):
    rev: int = Field(ge=0)
    key: str = Field(min_length=8, max_length=100)
    title: str = Field(default="Scope alignment meeting", min_length=1, max_length=200)
    discussion_id: str = ""
    proposed_slots: list[MeetingSlot] = Field(min_length=1, max_length=10)
    timezone: str = Field(default="UTC", min_length=1, max_length=80)
    include_auto_agenda: bool = True
    extra_agenda_items: list[str] = Field(default=[], max_length=20)


class MeetingOutcomeRequest(Base):
    rev: int = Field(ge=0)
    key: str = Field(min_length=8, max_length=100)
    outcome: str = Field(min_length=1, max_length=4000)


class MeetingOutcomeConfirmRequest(Base):
    rev: int = Field(ge=0)
    key: str = Field(min_length=8, max_length=100)


class ScopeChangeAnalyzeRequest(Base):
    rev: int = Field(ge=0)
    key: str = Field(min_length=8, max_length=100)
    message: str = Field(min_length=1, max_length=12000)
    use_ai: bool = True


class DeltaReviewCreateRequest(Base):
    rev: int = Field(ge=0)
    key: str = Field(min_length=8, max_length=100)
    change_ids: list[str] = Field(min_length=1, max_length=10)
    days: int = Field(default=7, ge=1, le=90)
    prices_minor: dict[str, Money] = {}
    effort_days: dict[str, Annotated[float, Field(ge=0, le=10000)]] = {}


class BudgetOptimizeRequest(Base):
    max_budget_minor: Money | None = None
    mandatory_card_ids: list[str] = []
    priorities: dict[str, int] = {}


class ConflictDetail(Base):
    severity: Literal["critical", "warning"]
    conflict_type: str
    message: str
    affected_keys: list[str] = []
    options: list[str] = []


class TimelineEstimate(Base):
    total_person_days: float
    estimated_elapsed_days: float
    parallel_tracks: dict[str, float] = {}
    target_timeline: str = ""
    schedule_note: str = ""


class BudgetBreakdown(Base):
    currency: Currency
    stated_budget_minor: int | None
    base_cost_minor: int | None
    extras_cost_minor: int
    revised_estimate_minor: int | None
    agreed_amount_minor: int | None
    budget_difference_minor: int | None
    budget_overrun_minor: int
    within_budget: bool | None
    estimate_complete: bool
    price_agreement_required: bool
    included_in_base_features: list[dict[str, Any]] = []
    selected_optional_features: list[dict[str, Any]] = []
    rejected_optional_features: list[dict[str, Any]] = []
    pending_optional_features: list[dict[str, Any]] = []
    unpriced_selected_features: list[str] = []


class ReadinessScore(Base):
    resolved_applicable: int
    total_applicable: int
    percentage: float
    label: str
    ready_for_approval: bool
    blocking_reasons: list[str] = []


class DashboardSummaryOut(Base):
    project_id: str
    title: str
    rev: int
    updated: str
    status: str
    archived: bool
    review_completion_percentage: float
    review_submitted: bool
    review_active: bool
    total_features: int = 0
    accepted_count: int = 0
    rejected_count: int = 0
    pending_count: int = 0
    deferred_count: int = 0
    discuss_count: int = 0
    last_activity_at: str = ""
    last_activity_summary: str = ""
    review_expires_at: int | None = None
    accepted_features: list[dict[str, Any]]
    rejected_features: list[dict[str, Any]]
    pending_discussions: int
    open_discussion_threads: list[dict[str, Any]]
    budget: BudgetBreakdown
    timeline: TimelineEstimate
    outstanding_conflicts: list[ConflictDetail]
    readiness: ReadinessScore
    recent_activity: list[dict[str, Any]]
