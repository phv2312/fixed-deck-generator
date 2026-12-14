from collections.abc import AsyncIterator

import pytest
from agents import Model, RunConfig

from decks.agents.catalog import SlideCatalog
from decks.agents.context import ProjectContext
from decks.agents.deck.factories import build_deck_agent
from decks.agents.interview.factories import build_interview_agent
from decks.agents.models import StreamEvent
from decks.agents.runner import DEFAULT_MAX_TURNS, ProjectRunner
from decks.models.plan import ContentBlock, Plan, PlannedSlide
from decks.repos import Repos


@pytest.fixture
def approved_plan() -> Plan:
    slides = [
        PlannedSlide(
            id=f"p{i}",
            kind="content",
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


def make_context(repos: Repos, model: Model | None = None) -> ProjectContext:
    return ProjectContext.create(repos, run_config=RunConfig(model=model, tracing_disabled=True))


def make_runner(
    run_config: RunConfig,
    *,
    runner_class: type[ProjectRunner] = ProjectRunner,
    max_turns: int = DEFAULT_MAX_TURNS,
) -> ProjectRunner:
    return runner_class(
        build_interview_agent(SlideCatalog().prompt),
        build_deck_agent(),
        run_config=run_config,
        max_turns=max_turns,
    )


async def stream_turn(
    runner: ProjectRunner, repos: Repos, query: str
) -> AsyncIterator[StreamEvent]:
    return await runner.start(query, make_context(repos))
