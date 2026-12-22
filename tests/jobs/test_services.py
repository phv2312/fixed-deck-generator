import asyncio

import httpx
import pytest
from agents.testing import ScriptedModel, assistant_message
from openai import APIConnectionError

from decks.agents.deck.models import SlideBrief, WrittenSlide
from decks.agents.exceptions import DeckBeingWrittenError, SlideNotWrittenError
from decks.agents.usage import UsageMeter
from decks.api.runs.payloads import RunResponse
from decks.jobs.models import HoldCode, Run, SlideTask
from decks.jobs.repos import JobStores
from decks.models.slides import Deck, Slide
from decks.models.usage import TokenUsage
from decks.repos import DeckRepository, ProjectRepositories, Repos
from decks.repos.exceptions import TokenBudgetExceededError
from decks.repos.usage import UsageRepository
from tests.agents.deck.conftest import SECTION, autospec_checker, make_writer
from tests.conftest import phase_of
from tests.jobs.conftest import (
    NEW,
    asked,
    fake_writer,
    finished,
    htmls,
    make_jobs,
    spawn,
    written,
    written_in_run,
)
from tests.polling import until

EDITED = SECTION.replace(">T<", ">edited<")


async def test_a_run_writes_the_deck(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    model = ScriptedModel([[assistant_message(NEW)] for _ in range(3)])
    jobs = make_jobs(stores, repositories, make_writer(model, autospec_checker()))

    await spawn(jobs)
    with pytest.raises(DeckBeingWrittenError):  # one full run: a second request would be lost
        await spawn(jobs)
    run = await finished(jobs)

    assert [t.status for t in run.slides] == ["done", "done", "done"]
    assert await htmls(project) == {"p1": NEW, "p2": NEW, "p3": NEW}
    assert await phase_of(project) == "generated"


async def test_a_restart_does_not_write_a_finished_slide_again(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    async def stop_at_p3(brief: SlideBrief) -> WrittenSlide:
        if brief.slide_id == "p3":
            await asyncio.Event().wait()
        return await written(brief)

    first = make_jobs(stores, repositories, fake_writer(stop_at_p3))
    await spawn(first)
    await written_in_run(stores, "p1")
    await written_in_run(stores, "p2")
    await first.shutdown()

    writer = fake_writer()
    second = make_jobs(stores, repositories, writer)
    await second.resume()
    run = await finished(second)

    assert asked(writer) == ["p3"]
    assert [t.starts for t in run.slides] == [1, 1, 1]  # a clean stop is not a crash


async def test_a_slide_that_stops_the_process_three_times_is_held(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    tasks = [SlideTask(slide_id="p1", starts=3), SlideTask(slide_id="p2"), SlideTask(slide_id="p3")]
    await stores.runs.save(Run(id="r", project_id="demo", slides=tasks))
    writer = fake_writer()
    jobs = make_jobs(stores, repositories, writer)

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
    stores: JobStores,
    repositories: ProjectRepositories,
    project: Repos,
    error: Exception,
    code: HoldCode,
) -> None:
    async def fail_p2(brief: SlideBrief) -> WrittenSlide:
        if brief.slide_id == "p2":
            raise error
        return await written(brief)

    jobs = make_jobs(stores, repositories, fake_writer(fail_p2))
    await spawn(jobs)
    run = await finished(jobs)

    assert [(t.slide_id, t.hold) for t in run.held] == [("p2", code)]
    assert (await htmls(project))["p1"] == NEW

    deck = await project.deck.get()
    await project.deck.commit(deck.with_slide(0, Slide(id="p1", html=EDITED)))
    writer = fake_writer()
    jobs = make_jobs(stores, repositories, writer)
    await jobs.retry("demo")
    await finished(jobs)

    assert asked(writer) == ["p2"]
    assert await htmls(project) == {"p1": EDITED, "p2": NEW, "p3": NEW}


async def test_edits_made_during_a_run_are_kept(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    old = [Slide(id=i, html=SECTION) for i in ("p1", "p2", "p3")]
    await project.deck.save(Deck(theme="green", slides=old))
    release = asyncio.Event()

    async def wait(brief: SlideBrief) -> WrittenSlide:
        await release.wait()
        return await written(brief)

    jobs = make_jobs(stores, repositories, fake_writer(wait))
    await spawn(jobs)
    deck = await project.deck.get()
    await project.deck.commit(deck.with_slide(0, Slide(id="p1", html=EDITED)))
    await project.plan.remove_slide("p2")
    await project.plan.move_slide("p3", None)
    release.set()
    run = await finished(jobs)

    assert run.kept == ["p1"]
    assert list((await htmls(project)).items()) == [("p3", NEW), ("p1", EDITED)]


async def test_cancel_stops_the_model_calls(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    async def never(brief: SlideBrief) -> WrittenSlide:
        await asyncio.Event().wait()
        return await written(brief)

    jobs = make_jobs(stores, repositories, fake_writer(never))
    await spawn(jobs)

    run = await jobs.cancel("demo")

    assert run is not None
    assert run.status == "cancelled"
    assert await stores.runs.running() == []
    assert await phase_of(project) == "approved"


async def test_a_slide_the_writer_gives_up_on_is_held(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    async def give_up(brief: SlideBrief) -> WrittenSlide:
        if brief.slide_id == "p2":
            raise SlideNotWrittenError(brief.slide_id, "no section")
        return await written(brief)

    jobs = make_jobs(stores, repositories, fake_writer(give_up))
    await spawn(jobs)
    run = await finished(jobs)

    assert [(t.slide_id, t.hold) for t in run.held] == [("p2", HoldCode.ERROR)]


async def test_a_retry_keeps_a_held_slide_that_was_edited_and_a_new_slide() -> None:
    plain = Slide(id="p1", html="plain")
    held = SlideTask(slide_id="p1", made=plain, hold=HoldCode.ERROR)
    run = Run(id="r", project_id="demo", status="done", slides=[held])
    deck = Deck(theme="green", slides=[Slide(id="p1", html="mine"), Slide(id="new", html="new")])

    run.retry(deck)

    [task] = run.slides
    assert (task.status, task.merged) == ("done", True)


async def test_two_starts_at_once_give_one_run(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    jobs = make_jobs(stores, repositories, fake_writer())

    first, second = await asyncio.gather(spawn(jobs), spawn(jobs), return_exceptions=True)

    assert isinstance(first, str)
    assert isinstance(second, DeckBeingWrittenError)
    await finished(jobs)


async def test_a_run_that_fails_leaves_the_building_phase(
    stores: JobStores,
    repositories: ProjectRepositories,
    project: Repos,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def broken(self: DeckRepository, deck: Deck) -> int:
        raise OSError

    monkeypatch.setattr(DeckRepository, "commit", broken)
    jobs = make_jobs(stores, repositories, fake_writer())

    await spawn(jobs)
    await finished(jobs, "failed")

    assert await phase_of(project) != "generating"


async def test_a_cancel_does_not_lose_the_tokens(
    stores: JobStores,
    repositories: ProjectRepositories,
    project: Repos,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recording, release = asyncio.Event(), asyncio.Event()
    record = UsageRepository.record

    async def slow_record(self: UsageRepository, usage: TokenUsage) -> None:
        recording.set()
        await release.wait()
        await record(self, usage)

    async def use_tokens(brief: SlideBrief, *, meter: UsageMeter, **_: object) -> WrittenSlide:
        meter.add(TokenUsage(requests=1, input=10, output=5))
        return await written(brief)

    monkeypatch.setattr(UsageRepository, "record", slow_record)
    writer = fake_writer()
    writer.write.side_effect = use_tokens
    jobs = make_jobs(stores, repositories, writer)
    await spawn(jobs)
    await recording.wait()

    await jobs.cancel("demo")  # while the tokens are being recorded
    release.set()

    async def recorded() -> bool:
        return (await project.usage.get()).used.requests > 0

    await until(recorded)
    assert (await project.usage.get()).used.requests == writer.write.call_count


async def test_each_task_says_why_it_used_its_deployment(  # FR-24
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    model = ScriptedModel([[assistant_message(NEW)] for _ in range(3)])
    jobs = make_jobs(stores, repositories, make_writer(model, autospec_checker()))

    await spawn(jobs)
    response = RunResponse.from_run(await finished(jobs))

    assert response is not None
    assert [s.route.split(":")[0] for s in response.slides] == [
        "cover slide is easy",
        "text slide is normal",
        "closing slide is easy",
    ]
    assert all("the only writer deployment" in s.route for s in response.slides)
