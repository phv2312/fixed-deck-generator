from unittest.mock import create_autospec

import pytest

from decks.agents.deck.models import SlideBrief
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.checker import SlideChecker
from decks.agents.deck.services.decision import DecisionModel
from decks.agents.deck.services.reviewer import SlideReviewer
from decks.agents.deck.services.writer import SlideWriter
from decks.agents.engine import AgentSpec
from decks.models.plan import ContentBlock, Plan, PlannedSlide
from tests.agents.scripted import ScriptedEngine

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


def make_writer(
    model: ScriptedEngine,
    checker: SlideChecker,
    reviewer: SlideReviewer | None = None,
    *,
    max_attempts: int = 3,
    concurrency: int = 2,
    decisions: DecisionModel | None = None,
) -> SlideWriter:
    return SlideWriter(
        AgentSpec[None](name="slide-writer", instructions="write"),
        DeckPrompts(),
        checker,
        reviewer,
        model,
        max_attempts=max_attempts,
        concurrency=concurrency,
        decisions=decisions,
    )


def autospec_checker() -> SlideChecker:
    return create_autospec(SlideChecker, instance=True)
