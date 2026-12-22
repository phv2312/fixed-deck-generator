import asyncio
from collections import defaultdict
from collections.abc import Awaitable, Callable
from pathlib import Path
from unittest.mock import AsyncMock, create_autospec
from uuid import uuid4

import pytest

from decks.agents.deck.models import SlideBrief, WrittenSlide
from decks.agents.deck.services.routing import Route
from decks.agents.deck.services.writer import SlideWriter
from decks.jobs.attempt import RunLimits
from decks.jobs.models import Run
from decks.jobs.repos import JobStores
from decks.jobs.services import DeckJobs
from decks.models.orders import SpawnOrder
from decks.models.plan import ContentBlock, Plan, PlannedSlide
from decks.repos import ProjectRepositories, Repos
from decks.slides.models import SlideHtml
from tests.agents.deck.conftest import SECTION
from tests.conftest import make_repositories

NEW = SECTION.replace(">T<", ">new<")
REQUEST = "Make the deck"

type Write = Callable[[SlideBrief], Awaitable[WrittenSlide]]


@pytest.fixture
def repositories(tmp_path: Path) -> ProjectRepositories:
    return make_repositories(tmp_path)


@pytest.fixture
async def project(repositories: ProjectRepositories) -> Repos:
    repos = await repositories.create("demo", "Demo")
    slides = [
        PlannedSlide(id=f"p{i}", purpose="explain", title=f"Slide {i}", content=ContentBlock())
        for i in (1, 2, 3)
    ]
    meta = {"audience": "board", "slide_count": "3"}
    await repos.plan.save(Plan(approved=True, theme="green", meta=meta, slides=slides))
    return repos


@pytest.fixture
def stores(tmp_path: Path) -> JobStores:
    return JobStores.at(tmp_path / "runs.db")


async def written(brief: SlideBrief) -> WrittenSlide:
    return WrittenSlide(html=SlideHtml(text=NEW))


def fake_writer(write: Write = written) -> SlideWriter:
    writer = create_autospec(SlideWriter, instance=True)

    async def side_effect(brief: SlideBrief, **_: object) -> WrittenSlide:
        return await write(brief)

    writer.write.side_effect = side_effect
    writer.route.return_value = Route(deployment="gpt", reason="text slide is normal")
    writer.checker.check_all = AsyncMock(side_effect=lambda slides, theme: [[] for _ in slides])
    return writer


def make_jobs(
    stores: JobStores,
    repositories: ProjectRepositories,
    writer: SlideWriter,
    *,
    run_tokens: int = 10**9,
    task_tokens: int = 10**9,
    clock: Callable[[], float] = lambda: 0.0,
    wake: Callable[[str], None] = lambda _: None,
) -> DeckJobs:
    limits = RunLimits(retry_seconds=0, run_tokens=run_tokens, task_tokens=task_tokens)
    return DeckJobs(
        stores,
        repositories,
        writer,
        defaultdict(asyncio.Lock),
        limits=limits,
        clock=clock,
        wake=wake,
    )


async def spawn(jobs: DeckJobs, order: SpawnOrder | None = None, *, key: str = "") -> str:
    return await jobs.spawn("demo", order or SpawnOrder(request=REQUEST), key=key or uuid4().hex)


async def finished(jobs: DeckJobs, status: str = "done") -> Run:
    async with asyncio.timeout(5):
        while True:
            run = await jobs.latest("demo")
            assert run is not None
            if run.status == status:
                return run
            await asyncio.sleep(0.01)


async def until(done: Callable[[], bool]) -> None:
    async with asyncio.timeout(5):
        while not done():
            await asyncio.sleep(0.01)


def asked(writer: SlideWriter) -> list[str]:
    return [call.args[0].slide_id for call in writer.write.call_args_list]


def briefs(writer: SlideWriter, slide_id: str) -> list[SlideBrief]:
    return [c.args[0] for c in writer.write.call_args_list if c.args[0].slide_id == slide_id]


async def htmls(repos: Repos) -> dict[str, str]:
    return {s.id: s.html for s in (await repos.deck.get()).slides}
