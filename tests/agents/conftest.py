from collections.abc import AsyncIterator

import pytest
from agents import Model, RunConfig

from decks.agents.catalog import SlideCatalog
from decks.agents.context import ProjectContext
from decks.agents.deck.factories import build_deck_agent
from decks.agents.interview.factories import build_interview_agent
from decks.agents.models import StreamEvent
from decks.agents.runner import ProjectRunner
from decks.models.plan import ContentBlock, Plan, SlideDraft
from decks.repos import Repos


@pytest.fixture
def approved_plan() -> Plan:
    """A complete, approved plan with two slides of kind content."""
    slides = [
        SlideDraft(
            id=f"p{i}",
            kind="content",
            purpose="explain",
            title=f"Slide {i}",
            content=ContentBlock(points=["Revenue grew 42%"]),
        )
        for i in (1, 2)
    ]
    return Plan(approved=True, meta={"audience": "board"}, slides=slides)


def make_context(repos: Repos, model: Model | None = None) -> ProjectContext:
    """Create a context whose LLM calls go to ``model``."""
    return ProjectContext.create(repos, run_config=RunConfig(model=model, tracing_disabled=True))


def make_runner(
    run_config: RunConfig,
    *,
    runner_class: type[ProjectRunner] = ProjectRunner,
) -> ProjectRunner:
    """Create a runner of ``runner_class`` whose LLM calls use ``run_config``."""
    return runner_class(
        build_interview_agent(SlideCatalog().prompt),
        build_deck_agent(),
        run_config=run_config,
    )


async def stream_turn(
    runner: ProjectRunner, repos: Repos, query: str
) -> AsyncIterator[StreamEvent]:
    """Start one turn of a project with a new context and return the event stream."""
    return await runner.start(query, make_context(repos))
