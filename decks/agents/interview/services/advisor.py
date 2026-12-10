from typing import Self

from decks.agents.context import ProjectContext
from decks.agents.exceptions import NoSlidesError
from decks.agents.interview.models import (
    CheckIssue,
    PlanCheck,
    PlanView,
)
from decks.agents.interview.services.variety import VarietyPolicy
from decks.agents.models import VarietyViolation
from decks.models.build import Phase
from decks.models.plan import Plan

MAX_CHECKS = 3  # the first final_check and two revisions


class PlanAdvisor:
    def __init__(self, variety: VarietyPolicy) -> None:
        self._variety = variety

    @classmethod
    def from_context(cls, ctx: ProjectContext) -> Self:
        return cls(VarietyPolicy.from_context(ctx))

    def variety(self, plan: Plan, *, complete: bool = False) -> list[VarietyViolation]:
        if not plan.slides:
            return []
        return self._variety.violations(plan, complete=complete)

    def next_action(self, plan: Plan) -> str:
        gaps = plan.meta_gaps
        if gaps:
            return (
                f"Ask the user with ask_user_question, or pick a default, then call set_meta "
                f"for: {', '.join(gaps)}."
            )
        if not plan.slides:
            return (
                "Make the pictures the slides need, then call add_plan_slides once with every "
                "slide. The first has kind title; the last has kind terminal, contact or statement."
            )
        issues = self.variety(plan, complete=True)
        if issues:
            return f"Fix {issues[0].line}. Then call final_check."
        return "Call final_check, then summarise the plan in two sentences and stop."

    def view(self, plan: Plan, phase: Phase) -> PlanView:
        return PlanView.of(plan, phase, self.variety(plan), self.next_action(plan))

    def final_check(self, plan: Plan, attempt: int) -> PlanCheck:
        """Check the plan. ``attempt`` counts this call among the checks of the turn."""
        if not plan.slides:
            raise NoSlidesError
        issues = [
            CheckIssue(slide_id=v.slide_id, fix=v.message)
            for v in self.variety(plan, complete=True)
        ]
        remaining = max(MAX_CHECKS - attempt, 0)
        return PlanCheck(
            revision=plan.revision,
            ok=not issues,
            issues=issues,
            checks_remaining=remaining,
            next_action=self._check_action(issues, remaining),
        )

    def _check_action(self, issues: list[CheckIssue], remaining: int) -> str:
        if not issues:
            return "The plan is complete. Summarise it in two sentences and stop."
        if remaining == 0:
            return "Stop revising. Summarise the plan and tell the user about the open issues."
        return (
            "Fix the issues with update_plan_slide, remove_plan_slide, move_plan_slide or "
            f"add_plan_slides, then call final_check again ({remaining} left)."
        )
