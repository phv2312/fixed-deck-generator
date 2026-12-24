from collections.abc import AsyncIterator
from unittest.mock import create_autospec

import pytest
from pydantic_ai import Agent
from pydantic_ai_harness.sub_agents import DelegationTasks

from decks import limits
from decks.agents.context import ProjectContext
from decks.agents.deck.factories import build_deck_agent, build_writer_agent
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.checker import SlideChecker
from decks.agents.deck.services.writing import SlideWriting
from decks.agents.interview.factories import build_interview_agent
from decks.agents.models import StreamEvent
from decks.agents.runner import ProjectRunner
from decks.models.plan import ContentBlock, Plan, PlannedSlide
from decks.repos import Repos
from tests.agents.scripted import ScriptedModel


@pytest.fixture
def approved_plan() -> Plan:
    slides = [
        PlannedSlide(
            id=f"p{i}",
            purpose="explain",
            title=f"Slide {i}",
            content=ContentBlock(points=["Revenue grew 42%"]),
        )
        for i in (1, 2)
    ]
    return Plan(
        approved=True,
        meta={"audience": "board", "slide_count": "2"},
        theme="green",
        slides=slides,
    )


def make_checker() -> SlideChecker:
    """A checker that finds no problem."""
    checker = create_autospec(SlideChecker, instance=True)
    checker.check_all.side_effect = lambda slides, theme: [[] for _ in slides]
    return checker


def make_context(repos: Repos, checker: SlideChecker | None = None) -> ProjectContext:
    return ProjectContext.create(repos, checker=checker or make_checker())


def make_writer(model: ScriptedModel, *, attempts: int = 3) -> Agent[ProjectContext, str]:
    return build_writer_agent(
        model, SlideWriting(None, DeckPrompts()), attempts=attempts, concurrency=2
    )


def make_runner(
    model: ScriptedModel,
    *,
    writer: ScriptedModel | None = None,
    tasks: DelegationTasks | None = None,
    runner_class: type[ProjectRunner] = ProjectRunner,
    max_turns: int = limits.TURN_MODEL_CALLS.value,
) -> ProjectRunner:
    return runner_class(
        build_interview_agent(model),
        build_deck_agent(model, make_writer(writer or ScriptedModel([]))),
        tasks=tasks or DelegationTasks(),
        max_turns=max_turns,
    )


async def stream_turn(
    runner: ProjectRunner, repos: Repos, query: str
) -> AsyncIterator[StreamEvent]:
    return await runner.start(query, make_context(repos))
