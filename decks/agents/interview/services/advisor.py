from decks.agents.exceptions import NoSlidesError
from decks.agents.interview.models import CheckIssue, PlanCheck, PlanView
from decks.models.build import Phase
from decks.models.plan import Plan

MAX_CHECKS = 3  # the first final_check and two revisions


class PlanAdvisor:
    """Tell the interview agent what the plan lacks and what to do next."""

    def next_action(self, plan: Plan) -> str:
        gaps = plan.meta_gaps
        if gaps:
            return (
                f"Ask the user with ask_user_question, or pick a default, then call set_meta "
                f"for: {', '.join(gaps)}."
            )
        if not plan.slides:
            return (
                "Call add_plan_slides once with every slide. The first has kind cover; "
                "the last has kind closing."
            )
        issues = self.issues(plan)
        if issues:
            return f"Fix slide {issues[0].slide_id}: {issues[0].fix} Then call final_check."
        return "Call final_check, then summarise the plan in two sentences and stop."

    def issues(self, plan: Plan) -> list[CheckIssue]:
        """What the writer lacks: a takeaway on a middle slide, and the slide count the user set."""
        found = [
            CheckIssue(
                slide_id=slide.id,
                fix="set content.summary: one sentence with a concrete fact, the takeaway.",
            )
            for slide in plan.slides[1:-1]
            if not slide.content.summary.strip()
        ]
        wanted = plan.meta.get("slide_count", "")
        if plan.slides and wanted.isdecimal() and int(wanted) != len(plan.slides):
            found.append(
                CheckIssue(
                    slide_id=plan.slides[-1].id,
                    fix=f"the plan has {len(plan.slides)} slides but slide_count is {wanted}: "
                    "add or remove slides, or call set_meta with the new slide_count.",
                )
            )
        return found

    def view(self, plan: Plan, phase: Phase) -> PlanView:
        return PlanView.of(plan, phase, self.issues(plan), self.next_action(plan))

    def final_check(self, plan: Plan, attempt: int) -> PlanCheck:
        """Check the plan. ``attempt`` counts this call among the checks of the turn."""
        if not plan.slides:
            raise NoSlidesError
        issues = self.issues(plan)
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
