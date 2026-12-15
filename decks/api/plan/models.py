from pydantic import BaseModel

from decks.agents.models import Question
from decks.models.build import Phase
from decks.models.plan import Plan


class PlanSnapshot(BaseModel):
    """The plan of a project, the phase, the plan issues and the question that waits."""

    plan: Plan
    phase: Phase
    issues: list[str]
    pending_question: Question | None

    @property
    def can_approve(self) -> bool:
        return not self.plan.missing and not self.plan.approved
