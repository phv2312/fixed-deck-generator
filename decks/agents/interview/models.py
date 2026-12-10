from pydantic import BaseModel

from decks.agents.models import VarietyViolation
from decks.models.build import Phase
from decks.models.plan import Plan


class PlanView(BaseModel):
    """Plan summary for the model: one line per meta key and per slide."""

    revision: int
    phase: Phase
    theme: str | None
    meta: list[str]
    slides: list[str]
    missing: list[str]
    variety: list[str]
    approved: bool
    next_action: str

    @classmethod
    def of(
        cls, plan: Plan, phase: Phase, variety: list[VarietyViolation], next_action: str
    ) -> "PlanView":
        return cls(
            revision=plan.revision,
            phase=phase,
            theme=plan.theme,
            meta=[f"{k}={v}" for k, v in plan.meta.items()],
            slides=[s.summary for s in plan.slides],
            missing=plan.missing,
            variety=[v.line for v in variety],
            approved=plan.approved,
            next_action=next_action,
        )


class CheckIssue(BaseModel):
    """One plan problem found by final_check, with the slide to change and how to fix it."""

    slide_id: str
    fix: str


class PlanCheck(BaseModel):
    """Result of final_check: concrete issues and what to do next."""

    revision: int
    ok: bool
    issues: list[CheckIssue]
    checks_remaining: int
    next_action: str
