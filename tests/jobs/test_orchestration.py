import asyncio
import json

import pytest
from agents.testing import ScriptedModel, assistant_message
from agents.usage import Usage
from pydantic import ValidationError

from decks.agents.deck.models import MadeSlide, Report, SlideBrief, SpawnOrder, WrittenSlide
from decks.agents.deck.services.generator import DeckGenerator
from decks.agents.usage import UsageMeter
from decks.jobs.exceptions import TaskCycleError
from decks.jobs.models import (
    JOBS,
    ORCHESTRATOR,
    HoldCode,
    Run,
    SlideTask,
)
from decks.jobs.repos import InboxRepository, JobStores
from decks.jobs.services import DeckJobs
from decks.models.plan import ContentBlock, PlannedSlideInput
from decks.models.slides import Deck, Slide
from decks.repos import ProjectRepositories, Repos
from decks.slides.models import Issue, SlideHtml
from tests.agents.deck.conftest import SECTION, autospec_checker, make_writer
from tests.jobs.conftest import (
    NEW,
    REQUEST,
    asked,
    briefs,
    fake_writer,
    finished,
    htmls,
    make_jobs,
    spawn,
    until,
    written,
)


def new_slide() -> PlannedSlideInput:
    return PlannedSlideInput(purpose="close", title="Thanks", content=ContentBlock())


def saying(takeaway: str) -> WrittenSlide:
    html = f'<section class="slide"><div class="take soft">{takeaway}</div></section>'
    return WrittenSlide(html=SlideHtml(text=html))


async def reply(text: str, brief: SlideBrief) -> WrittenSlide:
    """What the real writer does with the reply ``text``."""
    writer = make_writer(ScriptedModel([[assistant_message(text)]]), autospec_checker())
    return await writer.write(brief, meter=UsageMeter())


async def built(jobs: DeckJobs) -> None:
    await spawn(jobs)
    await finished(jobs)


async def test_a_command_that_is_delivered_again_makes_no_second_task(  # FR-4
    stores: JobStores,
    repositories: ProjectRepositories,
    project: Repos,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await built(make_jobs(stores, repositories, fake_writer()))

    async def lost(self: InboxRepository, ids: list[int]) -> None:
        pass  # the process dies before the ack

    monkeypatch.setattr(InboxRepository, "ack", lost)
    jobs = make_jobs(stores, repositories, fake_writer())
    await spawn(jobs, SpawnOrder(new_slides=[new_slide()]), key="k")
    await finished(jobs)
    monkeypatch.undo()
    assert await stores.inbox.pending("demo", JOBS)

    writer = fake_writer()
    again = make_jobs(stores, repositories, writer)
    await again.resume()
    await spawn(again, SpawnOrder(new_slides=[new_slide()]), key="k")
    run = await finished(again)
    await again.shutdown()

    assert [s.id for s in (await project.plan.get()).slides] == ["p1", "p2", "p3", "p4"]
    assert [t.slide_id for t in run.slides] == ["p4"]
    assert (asked(writer), await stores.inbox.pending("demo", JOBS)) == ([], [])


async def test_a_rewrite_changes_only_its_slides_and_keeps_the_phase(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    await built(make_jobs(stores, repositories, fake_writer()))
    writer = fake_writer(lambda _: asyncio.sleep(0, saying("again")))
    jobs = make_jobs(stores, repositories, writer)

    await spawn(jobs, SpawnOrder(slide_ids=["p2"], instruction="make it red"))
    assert await project.project.phase() == "generated"
    await finished(jobs)

    [brief] = briefs(writer, "p2")
    assert (brief.instruction, brief.current_html) == ("make it red", NEW)
    assert asked(writer) == ["p2"]
    assert (await htmls(project))["p1"] == NEW
    assert "again" in (await htmls(project))["p2"]


async def test_the_brief_holds_each_message_of_the_user_verbatim(  # FR-12, FR-17
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    release = asyncio.Event()

    async def wait(brief: SlideBrief) -> WrittenSlide:
        await release.wait()
        return await written(brief)

    writer = fake_writer(wait)
    jobs = make_jobs(stores, repositories, writer)
    await spawn(jobs, SpawnOrder(request='Làm deck về "cache"\nnhé'))
    await until(lambda: len(asked(writer)) == 2)  # p3 waits for p1 and p2

    await jobs.steer("demo", "Ngắn thôi!", ["p1"], restart=False, key="s")
    assert asked(writer).count("p1") == 1  # the writer is not stopped
    release.set()
    await finished(jobs)

    first, second = briefs(writer, "p1")
    assert first.messages == ['Làm deck về "cache"\nnhé']
    assert second.messages == ['Làm deck về "cache"\nnhé', "Ngắn thôi!"]
    assert second.current_html == NEW
    assert await stores.inbox.pending("demo", "writer:p1") == []


async def test_a_steer_rewrites_a_slide_that_the_run_already_wrote(  # FR-17
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    release = asyncio.Event()

    async def wait_for_p2(brief: SlideBrief) -> WrittenSlide:
        if brief.slide_id == "p2":
            await release.wait()
        return await written(brief)

    writer = fake_writer(wait_for_p2)
    jobs = make_jobs(stores, repositories, writer)
    await spawn(jobs)
    await until(lambda: len(asked(writer)) == 2)
    await asyncio.sleep(0.05)  # p1 is done

    await jobs.steer("demo", "In English", ["p1"], restart=False, key="s")
    await until(lambda: asked(writer).count("p1") == 2)
    release.set()
    run = await finished(jobs)

    assert briefs(writer, "p1")[1].messages == [REQUEST, "In English"]
    assert [t.status for t in run.slides] == ["done", "done", "done"]


async def test_a_slide_can_be_added_while_the_deck_is_written(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    release = asyncio.Event()

    async def wait(brief: SlideBrief) -> WrittenSlide:
        await release.wait()
        return await written(brief)

    writer = fake_writer(wait)
    jobs = make_jobs(stores, repositories, writer)
    await project.deck.save(deck_of("p1", "p2", "p3"))
    first = await spawn(jobs)
    await until(lambda: len(asked(writer)) == 2)

    second = await spawn(jobs, SpawnOrder(new_slides=[new_slide()]))
    release.set()
    run = await finished(jobs)

    assert first == second
    assert list(await htmls(project)) == ["p1", "p2", "p3", "p4"]
    assert [t.status for t in run.slides] == ["done"] * 4
    assert sorted(asked(writer)) == ["p1", "p2", "p3", "p4"]


async def test_a_steer_with_restart_stops_the_writer_and_stays_until_it_is_read(  # FR-17
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    hang = asyncio.Event()

    async def wait(brief: SlideBrief) -> WrittenSlide:
        await hang.wait()
        return await written(brief)

    writer = fake_writer(wait)
    jobs = make_jobs(stores, repositories, writer)
    await spawn(jobs)
    await until(lambda: len(asked(writer)) == 2)

    await jobs.steer("demo", "In English", ["p1"], restart=True, key="s")
    await until(lambda: asked(writer).count("p1") == 2)

    assert briefs(writer, "p1")[1].messages == [REQUEST, "In English"]
    assert [m.body for m in await stores.inbox.pending("demo", "writer:p1")] == ["In English"]
    hang.set()
    await finished(jobs)
    assert await stores.inbox.pending("demo", "writer:p1") == []


async def test_a_theme_change_during_a_run_recolors_and_rechecks_the_deck(  # FR-17
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    release = asyncio.Event()

    async def wait(brief: SlideBrief) -> WrittenSlide:
        await release.wait()
        return await written(brief)

    writer = fake_writer(wait)
    jobs = make_jobs(stores, repositories, writer)
    await spawn(jobs)
    generator = DeckGenerator(project.plan, project.deck, project.assets, project.review, writer)
    await generator.set_theme("orange")
    release.set()
    await finished(jobs)

    assert (await project.deck.get()).theme == "orange"
    sections, theme = writer.checker.check_all.call_args.args
    assert (len(sections), theme) == (3, "orange")


async def test_the_summary_waits_for_the_content_and_reads_its_takeaways(  # FR-16
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    async def say(brief: SlideBrief) -> WrittenSlide:
        return saying(f"Takeaway of {brief.slide_id}")

    writer = fake_writer(say)
    jobs = make_jobs(stores, repositories, writer)

    await built(jobs)

    assert asked(writer)[-1] == "p3"
    assert briefs(writer, "p3")[0].takeaways == ["Slide 2: Takeaway of p2"]


def test_a_link_that_makes_a_cycle_is_refused() -> None:  # FR-16
    run = Run(id="r", project_id="demo", slides=[SlideTask(slide_id=i) for i in "abc"])
    run.link("a", "b")
    run.link("b", "c")

    with pytest.raises(TaskCycleError):
        run.link("c", "a")
    with pytest.raises(TaskCycleError):
        run.link("a", "a")

    assert run.slides[0].blocked_by == []


MADE = MadeSlide(slide=Slide(id="a", html=SECTION))


@pytest.mark.parametrize(
    ("task", "blocker_done", "actor", "rule"),
    [
        ({"hold": HoldCode.QUESTION, "made": MADE}, False, "human", "asks-the-user"),
        ({"hold": HoldCode.REPORT}, False, "orchestrator", "held"),
        ({"made": MADE}, False, "nobody", "written"),
        ({}, False, "blocker", "blocked"),
        ({}, True, "writer", "ready"),
    ],
)
def test_whose_turn_it_is(  # FR-14
    task: dict[str, object], blocker_done: bool, actor: str, rule: str
) -> None:
    blocker = SlideTask(slide_id="b", made=MADE if blocker_done else None)
    one = SlideTask.model_validate({"slide_id": "a", "blocked_by": ["b"], **task})
    run = Run(id="r", project_id="demo", slides=[blocker, one])

    assert (run.turn(one), one.rule) == (actor, rule)


@pytest.mark.parametrize(
    "report",
    [{"status": "bogus"}, {"status": "failed"}, {"status": "waiting_for", "reason": "x"}],
)
def test_a_report_that_breaks_the_schema_is_refused(report: dict[str, str]) -> None:  # FR-13
    with pytest.raises(ValidationError):
        Report.model_validate(report)


async def test_a_reply_with_a_bad_report_is_asked_again(  # FR-13
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    model = ScriptedModel([[assistant_message('{"status": "bogus"}')], [assistant_message(NEW)]])
    jobs = make_jobs(stores, repositories, make_writer(model, autospec_checker()))
    await project.deck.save(deck_of("p1", "p2", "p3"))

    await spawn(jobs, SpawnOrder(slide_ids=["p1"]))
    run = await finished(jobs)

    [task] = run.slides
    assert (task.status, task.report) == ("done", Report(status="finished"))


def deck_of(*ids: str) -> Deck:
    return Deck(theme="green", slides=[Slide(id=i, html=SECTION) for i in ids])


@pytest.mark.parametrize(
    ("status", "hold", "questions"),
    [
        ("needs_human", HoldCode.QUESTION, ["Which year?"]),
        ("needs_orchestrator", HoldCode.REPORT, []),
        ("failed", HoldCode.REPORT, []),
    ],
)
async def test_a_writer_report_holds_the_slide_and_wakes_the_orchestrator(  # FR-13
    stores: JobStores,
    repositories: ProjectRepositories,
    project: Repos,
    status: str,
    hold: HoldCode,
    questions: list[str],
) -> None:
    async def report(brief: SlideBrief) -> WrittenSlide:
        if brief.slide_id != "p2":
            return await written(brief)
        return await reply(json.dumps({"status": status, "reason": "Which year?"}), brief)

    woken: list[str] = []
    jobs = make_jobs(stores, repositories, fake_writer(report), wake=woken.append)
    await built(jobs)
    run = await finished(jobs)

    assert [(t.slide_id, t.hold) for t in run.held] == [("p2", hold)]
    assert [q.text for q in await jobs.questions("demo")] == questions
    assert list((await jobs.reports("demo")).values()) == [f"p2 {status}: Which year?"]
    assert woken == ["demo"]


async def test_a_slide_that_waits_for_another_is_written_after_it(  # FR-13, FR-16
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    async def wait_for_p2(brief: SlideBrief) -> WrittenSlide:
        if brief.slide_id == "p1" and not brief.takeaways:
            said = {"status": "waiting_for", "reason": "figures", "slide_ids": ["p2"]}
            return await reply(json.dumps(said), brief)
        return saying(f"Takeaway of {brief.slide_id}")

    writer = fake_writer(wait_for_p2)
    jobs = make_jobs(stores, repositories, writer)
    await built(jobs)
    run = await finished(jobs)

    assert briefs(writer, "p1")[-1].takeaways == ["Slide 2: Takeaway of p2"]
    assert run.held == []


async def test_an_answer_reaches_the_next_writer_of_the_slide(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    woken: list[str] = []
    writer = fake_writer()
    jobs = make_jobs(stores, repositories, writer, wake=woken.append)
    await built(jobs)
    await jobs.ask("demo", "Which year?", options=["2025"], slide_id="p1")
    [question] = await jobs.questions("demo")

    await jobs.answer("demo", question.id, "2025")
    await spawn(jobs, SpawnOrder(slide_ids=["p1"]))
    await finished(jobs)

    assert briefs(writer, "p1")[-1].messages == [
        REQUEST,
        "Question: Which year?\nAnswer of the user: 2025",
    ]
    assert await jobs.questions("demo") == []
    assert set(woken) == {"demo"}


async def test_the_same_errors_three_times_go_to_the_user(  # FR-7
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    async def broken(brief: SlideBrief) -> WrittenSlide:
        issue = Issue(code="text-overflow", message="cut")
        return WrittenSlide(html=SlideHtml(text=NEW), issues=[issue])

    jobs = make_jobs(stores, repositories, fake_writer(broken))
    await built(jobs)
    for _ in range(2):
        await jobs.ack(list(await jobs.reports("demo")))
        await spawn(jobs, SpawnOrder(slide_ids=["p1"]))
        await finished(jobs)

    assert [q.slide_id for q in await jobs.questions("demo")] == ["p1"]
    assert await jobs.reports("demo") == {}  # the orchestrator is not asked to try again


@pytest.mark.parametrize("cap", ["run_tokens", "task_tokens"])
async def test_a_slide_over_a_token_cap_is_held_with_a_question(  # FR-8
    stores: JobStores, repositories: ProjectRepositories, project: Repos, cap: str
) -> None:
    async def costly(
        brief: SlideBrief, *, meter: UsageMeter, budget_check: object, **_: object
    ) -> WrittenSlide:
        for _attempt in range(2):
            await budget_check()  # type: ignore[operator]
            meter.add(Usage(requests=1, input_tokens=100, total_tokens=100))
        return await written(brief)

    writer = fake_writer()
    writer.write.side_effect = costly
    jobs = make_jobs(stores, repositories, writer, **{cap: 100})

    await built(jobs)
    run = await finished(jobs)

    assert [t.hold for t in run.held] == [HoldCode.BUDGET] * 3
    assert len(await jobs.questions("demo")) == 3
    assert run.tokens == (await project.usage.get()).used.total


async def test_a_silent_writer_is_retried_then_reported_then_asked_about(  # FR-15
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    now = 0.0

    async def silent(brief: SlideBrief, *, beat: object, **_: object) -> WrittenSlide:
        beat()  # type: ignore[operator]
        await asyncio.Event().wait()
        return await written(brief)

    writer = fake_writer()
    writer.write.side_effect = silent
    woken: list[str] = []
    jobs = make_jobs(stores, repositories, writer, clock=lambda: now, wake=woken.append)
    await project.deck.save(deck_of("p1", "p2", "p3"))
    await spawn(jobs, SpawnOrder(slide_ids=["p1"]))
    await until(lambda: len(asked(writer)) == 1)

    now = 100.0
    await jobs.tick()
    assert len(asked(writer)) == 1  # not silent for long enough

    now = 121.0
    await jobs.tick()
    await until(lambda: len(asked(writer)) == 2)  # step 1: the call is cancelled and made again
    assert await jobs.reports("demo") == {}

    now = 242.0
    await jobs.tick()  # step 2: the orchestrator
    run = await finished(jobs)
    assert [t.hold for t in run.held] == [HoldCode.STALLED]
    assert list((await jobs.reports("demo")).values()) == ["p1 failed: the writer is silent"]
    assert await jobs.questions("demo") == []

    await spawn(jobs, SpawnOrder(slide_ids=["p1"]))
    await until(lambda: len(asked(writer)) == 3)
    now = 363.0
    await jobs.tick()  # step 3: the user
    run = await finished(jobs)
    assert [t.hold for t in run.held] == [HoldCode.QUESTION]
    assert [q.slide_id for q in await jobs.questions("demo")] == ["p1"]


async def test_close_accepts_held_slides_and_stops_a_run(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    hang = asyncio.Event()

    async def wait(brief: SlideBrief) -> WrittenSlide:
        await hang.wait()
        return await written(brief)

    jobs = make_jobs(stores, repositories, fake_writer(wait))
    await project.deck.save(deck_of("p1", "p2", "p3"))
    await spawn(jobs, SpawnOrder(new_slides=[new_slide()]))

    await jobs.close_tasks("demo", [], key="c")

    run = await jobs.latest("demo")
    assert run is not None
    assert run.status == "cancelled"
    assert [s.id for s in (await project.plan.get()).slides] == ["p1", "p2", "p3"]


async def test_a_new_run_still_shows_the_held_slides_of_the_last_one(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    async def fail_p2(brief: SlideBrief) -> WrittenSlide:
        if brief.slide_id == "p2":
            raise RuntimeError
        return await written(brief)

    jobs = make_jobs(stores, repositories, fake_writer(fail_p2))
    await built(jobs)

    await spawn(jobs, SpawnOrder(slide_ids=["p1"]))
    run = await finished(jobs)
    assert [t.slide_id for t in run.held] == ["p2"]

    await jobs.close_tasks("demo", [], key="c")
    run = await finished(jobs)
    assert run.held == []
    assert (await stores.inbox.pending("demo", ORCHESTRATOR))[0].body.startswith("p2 failed")
