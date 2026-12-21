import asyncio
from collections import defaultdict
from collections.abc import Awaitable, Callable
from pathlib import Path
from unittest.mock import create_autospec

import httpx
import pytest
from agents.testing import ScriptedModel, assistant_message
from agents.usage import Usage
from openai import APIConnectionError

from decks.agents.deck.models import MadeSlide, SlideBrief, WrittenSlide
from decks.agents.deck.services.writer import SlideWriter
from decks.agents.exceptions import SlideNotWrittenError
from decks.agents.usage import UsageMeter
from decks.jobs.models import HoldCode, Run, SlideTask
from decks.jobs.repos import RunRepository
from decks.jobs.services import DeckJobs
from decks.models.plan import ContentBlock, Plan, PlannedSlide
from decks.models.slides import Deck, Slide
from decks.models.usage import TokenUsage
from decks.repos import ProjectRepositories, Repos
from decks.repos.exceptions import TokenBudgetExceededError
from decks.repos.usage import UsageRepository
from decks.slides.models import SlideHtml
from tests.agents.deck.conftest import SECTION, autospec_checker, make_writer
from tests.conftest import make_repositories, phase_of

NEW = SECTION.replace(">T<", ">new<")
EDITED = SECTION.replace(">T<", ">edited<")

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
def runs(tmp_path: Path) -> RunRepository:
    return RunRepository(tmp_path / "runs.db")


async def written(brief: SlideBrief) -> WrittenSlide:
    return WrittenSlide(html=SlideHtml(text=NEW))


def fake_writer(write: Write = written) -> SlideWriter:
    writer = create_autospec(SlideWriter, instance=True)

    async def side_effect(brief: SlideBrief, **_: object) -> WrittenSlide:
        return await write(brief)

    writer.write.side_effect = side_effect
    return writer


def make_jobs(
    runs: RunRepository, repositories: ProjectRepositories, writer: SlideWriter
) -> DeckJobs:
    return DeckJobs(runs, repositories, writer, defaultdict(asyncio.Lock), retry_seconds=0)


async def finished(jobs: DeckJobs, status: str = "done") -> Run:
    async with asyncio.timeout(5):
        while True:
            run = await jobs.latest("demo")
            assert run is not None
            if run.status == status:
                return run
            await asyncio.sleep(0.01)


def asked(writer: SlideWriter) -> list[str]:
    return [call.args[0].slide_id for call in writer.write.call_args_list]


async def htmls(repos: Repos) -> dict[str, str]:
    return {s.id: s.html for s in (await repos.deck.get()).slides}


async def test_a_run_writes_the_deck(
    runs: RunRepository, repositories: ProjectRepositories, project: Repos
) -> None:
    model = ScriptedModel([[assistant_message(NEW)] for _ in range(3)])
    jobs = make_jobs(runs, repositories, make_writer(model, autospec_checker()))

    run_id = await jobs.start("demo")
    assert await jobs.start("demo") == run_id  # one run for each project
    run = await finished(jobs)

    assert [t.status for t in run.slides] == ["done", "done", "done"]
    assert await htmls(project) == {"p1": NEW, "p2": NEW, "p3": NEW}
    assert await phase_of(project) == "generated"


async def test_a_restart_does_not_write_a_finished_slide_again(
    runs: RunRepository, repositories: ProjectRepositories, project: Repos
) -> None:
    async def stop_at_p3(brief: SlideBrief) -> WrittenSlide:
        if brief.slide_id == "p3":
            await asyncio.Event().wait()
        return await written(brief)

    first = make_jobs(runs, repositories, fake_writer(stop_at_p3))
    await first.start("demo")
    async with asyncio.timeout(5):
        while sum(t.made is not None for t in (await runs.running())[0].slides) < 2:
            await asyncio.sleep(0.01)
    await first.close()

    writer = fake_writer()
    second = make_jobs(runs, repositories, writer)
    await second.resume()
    run = await finished(second)

    assert asked(writer) == ["p3"]
    assert [t.starts for t in run.slides] == [1, 1, 1]  # a clean stop is not a crash


async def test_a_slide_that_stops_the_process_three_times_is_held(
    runs: RunRepository, repositories: ProjectRepositories, project: Repos
) -> None:
    await runs.save(Run(id="r", project_id="demo", slides=[SlideTask(slide_id="p1", starts=3)]))
    writer = fake_writer()
    jobs = make_jobs(runs, repositories, writer)

    await jobs.resume()
    run = await finished(jobs)

    assert [t.hold for t in run.held] == [HoldCode.CRASHED]
    assert asked(writer) == ["p2", "p3"]


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (APIConnectionError(request=httpx.Request("POST", "http://x")), HoldCode.PROVIDER),
        (TokenBudgetExceededError("demo", 2, 1), HoldCode.BUDGET),
        (RuntimeError("boom"), HoldCode.ERROR),
    ],
)
async def test_a_failing_slide_is_held_and_a_retry_writes_only_it(
    runs: RunRepository,
    repositories: ProjectRepositories,
    project: Repos,
    error: Exception,
    code: HoldCode,
) -> None:
    async def fail_p2(brief: SlideBrief) -> WrittenSlide:
        if brief.slide_id == "p2":
            raise error
        return await written(brief)

    jobs = make_jobs(runs, repositories, fake_writer(fail_p2))
    await jobs.start("demo")
    run = await finished(jobs)

    assert [(t.slide_id, t.hold) for t in run.held] == [("p2", code)]
    assert (await htmls(project))["p1"] == NEW

    deck = await project.deck.get()
    await project.deck.commit(deck.with_slide(0, Slide(id="p1", html=EDITED)))
    writer = fake_writer()
    jobs = make_jobs(runs, repositories, writer)
    await jobs.retry("demo")
    await finished(jobs)

    assert asked(writer) == ["p2"]
    assert await htmls(project) == {"p1": EDITED, "p2": NEW, "p3": NEW}


async def test_edits_made_during_a_run_are_kept(
    runs: RunRepository, repositories: ProjectRepositories, project: Repos
) -> None:
    old = [Slide(id=i, html=SECTION) for i in ("p1", "p2", "p3")]
    await project.deck.save(Deck(theme="green", slides=old))
    release = asyncio.Event()

    async def wait(brief: SlideBrief) -> WrittenSlide:
        await release.wait()
        return await written(brief)

    jobs = make_jobs(runs, repositories, fake_writer(wait))
    await jobs.start("demo")
    deck = await project.deck.get()
    await project.deck.commit(deck.with_slide(0, Slide(id="p1", html=EDITED)))
    await project.plan.remove_slide("p2")
    await project.plan.move_slide("p3", None)
    release.set()
    run = await finished(jobs)

    assert run.kept == ["p1"]
    assert list((await htmls(project)).items()) == [("p3", NEW), ("p1", EDITED)]


async def test_cancel_stops_the_model_calls(
    runs: RunRepository, repositories: ProjectRepositories, project: Repos
) -> None:
    async def never(brief: SlideBrief) -> WrittenSlide:
        await asyncio.Event().wait()
        return await written(brief)

    jobs = make_jobs(runs, repositories, fake_writer(never))
    await jobs.start("demo")

    run = await jobs.cancel("demo")

    assert run is not None
    assert run.status == "cancelled"
    assert await runs.running() == []
    assert await phase_of(project) == "approved"


async def test_a_slide_the_writer_gives_up_on_is_held(
    runs: RunRepository, repositories: ProjectRepositories, project: Repos
) -> None:
    async def give_up(brief: SlideBrief) -> WrittenSlide:
        if brief.slide_id == "p2":
            raise SlideNotWrittenError(brief.slide_id, "no section")
        return await written(brief)

    jobs = make_jobs(runs, repositories, fake_writer(give_up))
    await jobs.start("demo")
    run = await finished(jobs)

    assert [(t.slide_id, t.hold) for t in run.held] == [("p2", HoldCode.ERROR)]


async def test_a_retry_keeps_a_held_slide_that_was_edited_and_a_new_slide() -> None:
    plain = Slide(id="p1", html="plain")
    held = SlideTask(slide_id="p1", made=MadeSlide(slide=plain), hold=HoldCode.ERROR)
    run = Run(id="r", project_id="demo", status="done", slides=[held])
    deck = Deck(theme="green", slides=[Slide(id="p1", html="mine"), Slide(id="new", html="new")])

    run.retry(deck)

    assert [(t.slide_id, t.status) for t in run.slides] == [("p1", "done"), ("new", "done")]
    assert [t.made.slide.html for t in run.slides if t.made] == ["mine", "new"]


async def test_two_starts_at_once_give_one_run(
    runs: RunRepository, repositories: ProjectRepositories, project: Repos
) -> None:
    jobs = make_jobs(runs, repositories, fake_writer())

    first, second = await asyncio.gather(jobs.start("demo"), jobs.start("demo"))

    assert first == second
    await finished(jobs)


async def test_a_run_that_fails_leaves_the_building_phase(
    runs: RunRepository, repositories: ProjectRepositories, project: Repos
) -> None:
    await runs.save(Run(id="r", project_id="demo"))
    await project.project.set_phase("generating")
    await project.plan.save(Plan(meta={}, slides=[]))  # not ready: the run cannot go on
    jobs = make_jobs(runs, repositories, fake_writer())

    await jobs.resume()
    await finished(jobs, "failed")

    assert await phase_of(project) != "generating"


async def test_a_cancel_does_not_lose_the_tokens(
    runs: RunRepository,
    repositories: ProjectRepositories,
    project: Repos,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recording = asyncio.Event()
    record = UsageRepository.record

    async def slow_record(self: UsageRepository, usage: TokenUsage) -> None:
        recording.set()
        await asyncio.sleep(0.05)
        await record(self, usage)

    async def use_tokens(brief: SlideBrief, *, meter: UsageMeter, **_: object) -> WrittenSlide:
        meter.add(Usage(requests=1, input_tokens=10, output_tokens=5, total_tokens=15))
        return await written(brief)

    monkeypatch.setattr(UsageRepository, "record", slow_record)
    writer = fake_writer()
    writer.write.side_effect = use_tokens
    jobs = make_jobs(runs, repositories, writer)
    await jobs.start("demo")
    await recording.wait()

    await jobs.cancel("demo")
    await asyncio.sleep(0.2)

    assert (await project.usage.get()).used.requests == writer.write.call_count
