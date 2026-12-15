from pydantic import BaseModel, Field

from decks.models.build import Phase
from decks.models.plan import Plan
from decks.repos.exceptions import SlideNotFoundError


class CheckIssue(BaseModel):
    """One plan problem found by final_check, with the slide to change and how to fix it."""

    slide_id: str
    fix: str


class MetaView(BaseModel):
    """What a meta tool returns: the plan facts and what is still missing."""

    meta: list[str]
    theme: str | None
    missing: list[str]
    phase: Phase
    next_action: str


class SlideView(BaseModel):
    """What a single-slide tool returns: that slide only."""

    id: str
    summary: str
    issues: list[str]
    phase: Phase
    next_action: str


class OrderView(BaseModel):
    """What a tool that changes the slide order returns: the ids in order."""

    order: list[str]
    issues: list[str]
    phase: Phase
    next_action: str


class PlanView(BaseModel):
    """The whole plan. The tools return a smaller view of it, see the methods below."""

    revision: int
    phase: Phase
    theme: str | None
    meta: list[str]
    slides: dict[str, str]  # slide id -> summary
    missing: list[str]
    issues: list[str]
    approved: bool
    next_action: str
    issues_by_slide: dict[str, list[str]] = Field(default_factory=dict, exclude=True)

    @classmethod
    def of(cls, plan: Plan, phase: Phase, issues: list[CheckIssue], next_action: str) -> "PlanView":
        by_slide: dict[str, list[str]] = {}
        for issue in issues:
            by_slide.setdefault(issue.slide_id, []).append(issue.fix)
        return cls(
            revision=plan.revision,
            phase=phase,
            theme=plan.theme,
            meta=[f"{k}={v}" for k, v in plan.meta.items()],
            slides={s.id: s.summary for s in plan.slides},
            missing=plan.missing,
            issues=[f"slide {i.slide_id}: {i.fix}" for i in issues],
            approved=plan.approved,
            next_action=next_action,
            issues_by_slide=by_slide,
        )

    @property
    def meta_view(self) -> MetaView:
        return MetaView(
            meta=self.meta,
            theme=self.theme,
            missing=self.missing,
            phase=self.phase,
            next_action=self.next_action,
        )

    def slide_view(self, slide_id: str) -> SlideView:
        summary = self.slides.get(slide_id)
        if summary is None:
            raise SlideNotFoundError(slide_id=slide_id)
        return SlideView(
            id=slide_id,
            summary=summary,
            issues=self.issues_by_slide.get(slide_id, []),
            phase=self.phase,
            next_action=self.next_action,
        )

    @property
    def order_view(self) -> OrderView:
        return OrderView(
            order=list(self.slides),
            issues=self.issues,
            phase=self.phase,
            next_action=self.next_action,
        )


class PlanCheck(BaseModel):
    """Result of final_check: concrete issues and what to do next."""

    revision: int
    ok: bool
    issues: list[CheckIssue]
    checks_remaining: int
    next_action: str
