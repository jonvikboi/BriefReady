"""Isolated Google OR-Tools CP-SAT constraint-based scope recommendation service.

Maximizes developer-defined feature priority within a target budget while strictly
respecting mandatory features, prerequisites, exclusions, and incompatibilities.
Never auto-applies changes and never silently drops mandatory requirements on infeasibility.
"""

from .schemas import Draft


def _is_ortools_available() -> bool:
    try:
        from ortools.sat.python import cp_model  # noqa: F401

        return True
    except ImportError:
        return False


def recommend_scope(
    draft: Draft,
    est_meta: dict | None = None,
    max_budget_minor: int | None = None,
    mandatory_card_ids: list[str] | None = None,
    priority_overrides: dict[str, int] | None = None,
) -> dict:
    """Solve for optimal priority-maximizing feature bundle within budget."""
    est_meta = est_meta or {}
    priority_overrides = priority_overrides or {}
    mandatory_set = set(mandatory_card_ids or [])

    budget_limit = (
        max_budget_minor if max_budget_minor is not None else draft.budget
    )
    if budget_limit is None:
        return dict(
            feasible=False,
            solver="ortools_cp_sat" if _is_ortools_available() else "exact_fallback",
            message="A budget limit is required to compute a recommendation.",
            conflicts=["No stated budget or target max_budget_minor provided."],
            selected_cards=[],
            dropped_optional_cards=[],
            estimated_cost_minor=draft.base,
            budget_limit_minor=None,
            remaining_budget_minor=None,
            total_priority_score=0,
            advisory_only=True,
        )

    base_cost = draft.base or 0
    binary_cards = [c for c in draft.cards if c.kind == "binary"]
    card_map = {c.id: c for c in binary_cards}
    excluded_item_ids = {
        i.id for i in draft.items if i.classification == "Excluded"
    }

    # Gather metadata per card
    priorities: dict[str, int] = {}
    costs: dict[str, int | None] = {}
    for c in binary_cards:
        em = est_meta.get(c.id) or {}
        if em.get("mandatory"):
            mandatory_set.add(c.id)
        prio = int(priority_overrides.get(c.id, em.get("priority", 3)))
        priorities[c.id] = max(1, min(5, prio))
        costs[c.id] = 0 if c.included else c.price

    # Pre-check structural infeasibility so explanations are crystal clear
    conflicts: list[str] = []
    if base_cost > budget_limit:
        over = base_cost - budget_limit
        conflicts.append(
            f"Base project cost ({draft.currency} {base_cost / 100:.2f}) already exceeds the budget limit "
            f"({draft.currency} {budget_limit / 100:.2f}) by {draft.currency} {over / 100:.2f}."
        )

    # Expand mandatory closure via Prerequisites / Follow-ups
    effective_mandatory = set(m for m in mandatory_set if m in card_map)
    changed = True
    while changed:
        changed = False
        for cid in list(effective_mandatory):
            c = card_map[cid]
            if (
                c.parent
                and c.parent in card_map
                and c.relation in ("Prerequisite", "Follow-up")
                and c.parent not in effective_mandatory
            ):
                effective_mandatory.add(c.parent)
                changed = True

    for cid in sorted(effective_mandatory):
        c = card_map[cid]
        if c.item and c.item in excluded_item_ids:
            conflicts.append(
                f"Mandatory feature '{c.question}' contradicts an explicit project exclusion."
            )
        if costs[cid] is None:
            conflicts.append(
                f"Mandatory feature '{c.question}' has no price estimate; set a cost before optimizing."
            )

    for c in binary_cards:
        if (
            c.parent
            and c.parent in card_map
            and c.relation in ("Alternative", "Incompatible")
            and c.id in effective_mandatory
            and c.parent in effective_mandatory
        ):
            conflicts.append(
                f"Mandatory features '{card_map[c.parent].question}' and '{c.question}' are mutually incompatible ({c.relation})."
            )

    if not conflicts:
        mandatory_cost = base_cost + sum(
            costs[cid] or 0 for cid in effective_mandatory
        )
        if mandatory_cost > budget_limit:
            over = mandatory_cost - budget_limit
            conflicts.append(
                f"Mandatory features plus base cost require {draft.currency} {mandatory_cost / 100:.2f}, "
                f"which exceeds the budget limit ({draft.currency} {budget_limit / 100:.2f}) by "
                f"{draft.currency} {over / 100:.2f}. Increase the budget or relax a mandatory requirement."
            )

    if conflicts:
        return dict(
            feasible=False,
            solver="ortools_cp_sat" if _is_ortools_available() else "exact_fallback",
            message="Constraints are infeasible without dropping mandatory requirements.",
            conflicts=conflicts,
            selected_cards=[],
            dropped_optional_cards=[],
            estimated_cost_minor=None,
            budget_limit_minor=budget_limit,
            remaining_budget_minor=None,
            total_priority_score=0,
            advisory_only=True,
        )

    unpriced_optional = [
        c.question
        for c in binary_cards
        if costs[c.id] is None and c.id not in effective_mandatory
    ]
    solvable_cards = [c for c in binary_cards if costs[c.id] is not None]
    solvable_ids = {c.id for c in solvable_cards}

    if _is_ortools_available():
        from ortools.sat.python import cp_model

        model = cp_model.CpModel()
        x = {c.id: model.new_bool_var(f"feat_{idx}") for idx, c in enumerate(solvable_cards)}

        # Mandatory constraints
        for cid in effective_mandatory:
            if cid in x:
                model.add(x[cid] == 1)

        # Exclusion constraints
        for c in solvable_cards:
            if c.item and c.item in excluded_item_ids:
                model.add(x[c.id] == 0)

        # Dependency & incompatibility constraints
        for c in solvable_cards:
            if not c.parent:
                continue
            if c.relation in ("Prerequisite", "Follow-up"):
                if c.parent in x:
                    model.add(x[c.id] <= x[c.parent])
                else:
                    # Parent is unpriced/non-binary so child cannot be auto-selected unless parent included
                    if draft.answers.get(c.parent) != "Include":
                        model.add(x[c.id] == 0)
            elif c.relation in ("Alternative", "Incompatible"):
                if c.parent in x:
                    model.add(x[c.id] + x[c.parent] <= 1)

        # Budget constraint (exact integer minor units)
        model.add(
            base_cost + sum((costs[c.id] or 0) * x[c.id] for c in solvable_cards)
            <= budget_limit
        )

        # Objective: maximize developer priority, breaking ties by lower cost
        max_cost_scale = max(1, budget_limit + 1)
        priority_weight = max_cost_scale * 2
        model.maximize(
            sum(
                (priorities[c.id] * priority_weight - (costs[c.id] or 0)) * x[c.id]
                for c in solvable_cards
            )
        )

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 5.0
        status = solver.solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return dict(
                feasible=False,
                solver="ortools_cp_sat",
                message="No feasible feature combination satisfies all mandatory and dependency constraints within budget.",
                conflicts=[
                    "CP-SAT solver proved constraints infeasible. Review mandatory requirements, incompatibilities, and budget."
                ],
                selected_cards=[],
                dropped_optional_cards=[],
                estimated_cost_minor=None,
                budget_limit_minor=budget_limit,
                remaining_budget_minor=None,
                total_priority_score=0,
                advisory_only=True,
            )

        chosen_ids = {c.id for c in solvable_cards if solver.value(x[c.id]) == 1}
        solver_name = "ortools_cp_sat"
    else:
        # Exact branch-and-bound fallback when ortools wheel is unavailable
        chosen_ids = _exact_fallback_solve(
            solvable_cards,
            solvable_ids,
            effective_mandatory,
            excluded_item_ids,
            costs,
            priorities,
            base_cost,
            budget_limit,
            draft,
        )
        if chosen_ids is None:
            return dict(
                feasible=False,
                solver="exact_fallback",
                message="No feasible feature combination satisfies all constraints within budget.",
                conflicts=[
                    "Constraints cannot be satisfied simultaneously within the given budget."
                ],
                selected_cards=[],
                dropped_optional_cards=[],
                estimated_cost_minor=None,
                budget_limit_minor=budget_limit,
                remaining_budget_minor=None,
                total_priority_score=0,
                advisory_only=True,
            )
        solver_name = "exact_fallback"

    selected = []
    dropped = []
    total_cost = base_cost
    total_prio = 0
    for c in binary_cards:
        entry = dict(
            card_id=c.id,
            question=c.question,
            priority=priorities[c.id],
            mandatory=c.id in effective_mandatory,
            additional_cost_minor=costs[c.id],
            included_in_base=c.included,
            effort_person_days=float(c.days),
        )
        if c.id in chosen_ids:
            selected.append(entry)
            total_cost += costs[c.id] or 0
            total_prio += priorities[c.id]
        else:
            dropped.append(entry)

    return dict(
        feasible=True,
        solver=solver_name,
        message=(
            "Optimal priority-maximizing scope found within budget. "
            "Recommendations are advisory until confirmed by developer and client."
        ),
        conflicts=[],
        unpriced_skipped=unpriced_optional,
        selected_cards=selected,
        dropped_optional_cards=dropped,
        estimated_cost_minor=total_cost,
        budget_limit_minor=budget_limit,
        remaining_budget_minor=budget_limit - total_cost,
        total_priority_score=total_prio,
        advisory_only=True,
    )


def _exact_fallback_solve(
    solvable_cards,
    solvable_ids,
    effective_mandatory,
    excluded_item_ids,
    costs,
    priorities,
    base_cost,
    budget_limit,
    draft,
):
    """Exact search fallback for small hackathon feature sets when OR-Tools is not installed."""
    best_score = None
    best_set = None

    def valid_choice(chosen: set[str]) -> bool:
        for cid in effective_mandatory:
            if cid in solvable_ids and cid not in chosen:
                return False
        for c in solvable_cards:
            if c.id not in chosen:
                continue
            if c.item and c.item in excluded_item_ids:
                return False
            if c.parent:
                if c.relation in ("Prerequisite", "Follow-up"):
                    if c.parent in solvable_ids and c.parent not in chosen:
                        return False
                    if c.parent not in solvable_ids and draft.answers.get(c.parent) != "Include":
                        return False
                elif c.relation in ("Alternative", "Incompatible"):
                    if c.parent in chosen:
                        return False
        return True

    def dfs(idx: int, current_cost: int, current_prio: int, chosen: set[str]):
        nonlocal best_score, best_set
        if current_cost > budget_limit:
            return
        if idx == len(solvable_cards):
            if valid_choice(chosen):
                score = (current_prio, -current_cost)
                if best_score is None or score > best_score:
                    best_score = score
                    best_set = set(chosen)
            return
        c = solvable_cards[idx]
        # Branch 1: Include (if not excluded)
        if not (c.item and c.item in excluded_item_ids):
            chosen.add(c.id)
            dfs(idx + 1, current_cost + (costs[c.id] or 0), current_prio + priorities[c.id], chosen)
            chosen.remove(c.id)
        # Branch 2: Exclude (if not mandatory)
        if c.id not in effective_mandatory:
            dfs(idx + 1, current_cost, current_prio, chosen)

    dfs(0, base_cost, 0, set())
    return best_set
