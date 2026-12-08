from dataclasses import dataclass

from pydantic import BaseModel

from decks.agents.models import VarietyViolation
from decks.models.build import Phase
from decks.models.plan import Plan, SlideDraft


class SlideRef(BaseModel):
    """Short reference to a plan slide, returned by the plan-slide tools."""

    id: str
    kind: str | None
    title: str
    plan_revision: int
    missing: list[str]
    variety: list[str]
    phase: Phase
    next_action: str

    @classmethod
    def of(
        cls,
        plan: Plan,
        draft: SlideDraft,
        phase: Phase,
        variety: list[VarietyViolation],
        next_action: str,
    ) -> "SlideRef":
        return cls(
            id=draft.id,
            kind=draft.kind,
            title=draft.title,
            plan_revision=plan.revision,
            missing=plan.missing,
            variety=[v.line for v in variety],
            phase=phase,
            next_action=next_action,
        )


class PlanView(BaseModel):
    """Plan summary for the model: one line per meta key and per slide."""

    revision: int
    theme: str | None
    meta: list[str]
    slides: list[str]
    missing: list[str]
    variety: list[str]
    approved: bool
    next_action: str

    @classmethod
    def of(cls, plan: Plan, variety: list[VarietyViolation], next_action: str) -> "PlanView":
        return cls(
            revision=plan.revision,
            theme=plan.theme,
            meta=[f"{k}={v}" for k, v in plan.meta.items()],
            slides=[f"{s.id} [{s.kind or '?'}] {s.title} - {s.purpose}" for s in plan.slides],
            missing=plan.missing,
            variety=[v.line for v in variety],
            approved=plan.approved,
            next_action=next_action,
        )


class PlanMetaView(BaseModel):
    """Meta keys of the plan after a meta change."""

    meta: list[str]
    theme: str | None
    missing: list[str]
    phase: Phase
    next_action: str

    @classmethod
    def of(cls, plan: Plan, phase: Phase, next_action: str) -> "PlanMetaView":
        return cls(
            meta=[f"{k}={v}" for k, v in plan.meta.items()],
            theme=plan.theme,
            missing=plan.missing,
            phase=phase,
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


@dataclass(frozen=True)
class PlanSlideChange:
    plan: Plan
    draft: SlideDraft
