from typing import ClassVar

from decks.api.payloads import QuestionResponse
from decks.api.plan.payloads import PlanResponse, PlanSlideResponse


class PlanExamples:
    READ: ClassVar[PlanResponse] = PlanResponse(
        phase="review",
        revision=4,
        approved=False,
        can_approve=True,
        theme="green",
        audience="Sales team",
        slides=[
            PlanSlideResponse(
                id="p1",
                purpose="Open the deck",
                title="Autumn launch",
                summary="What is new this autumn.",
                points=[],
            )
        ],
        missing=[],
        pending_question=None,
    )
    ASKING: ClassVar[PlanResponse] = PlanResponse(
        phase="interviewing",
        revision=0,
        approved=False,
        can_approve=False,
        theme="green",
        audience="",
        slides=[],
        missing=["audience", "theme", "slides"],
        pending_question=QuestionResponse(
            question="Who is the deck for?",
            options=["Students", "ML engineers"],
            allow_multiple=False,
            free_text=True,
        ),
    )
