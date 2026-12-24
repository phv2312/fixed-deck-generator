import pytest

from decks.agents.deck.models import SlideBrief
from decks.models.plan import ContentBlock, Plan, PlannedSlide

SECTION = '<section class="slide"><div class="t">T</div><div class="take">K</div></section>'
BAD = '<section class="slide"><div class="t">T</div></section>'


@pytest.fixture
def plan() -> Plan:
    slides = [
        PlannedSlide(
            id=f"p{i}",
            purpose="explain",
            title=f"Slide {i}",
            content=ContentBlock(summary="A fact."),
        )
        for i in (1, 2)
    ]
    return Plan(
        approved=True,
        meta={"audience": "board", "slide_count": "2"},
        theme="green",
        slides=slides,
    )


@pytest.fixture
def brief(plan: Plan) -> SlideBrief:
    return SlideBrief.of(plan, plan.slides[0], [])
