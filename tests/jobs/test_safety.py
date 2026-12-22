"""What the writers must not undo: a cancel, a hand edit and the words of the user."""

import asyncio

import httpx
import pytest
from openai import APIConnectionError

from decks import limits
from decks.agents.deck.models import SlideBrief, WrittenSlide
from decks.agents.exceptions import RunCancelledError, UnaskedRedrawError
from decks.jobs.attempt import RunLimits, SlideAttempt
from decks.jobs.models import JOBS, ORCHESTRATOR
from decks.jobs.repos import InboxRepository, JobStores
from decks.jobs.services import DeckJobs
from decks.models.orders import SpawnOrder
from decks.models.slides import Deck, Slide
from decks.repos import ProjectRepositories, Repos
from decks.slides.exceptions import ChromeFailedError
from tests.agents.deck.conftest import SECTION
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

EDITED = SECTION.replace(">T<", ">mine<")


def deck_of(*ids: str) -> Deck:
    return Deck(theme="green", slides=[Slide(id=i, html=SECTION) for i in ids])


class Gate:
    """A writer that waits until the test opens it."""

    def __init__(self) -> None:
        self.opened = asyncio.Event()

    async def write(self, brief: SlideBrief) -> WrittenSlide:
        await self.opened.wait()
        return await written(brief)


async def edit(repos: Repos, slide_id: str) -> None:
    deck = await repos.deck.get()
    index = deck.index_of(slide_id)
    assert index is not None
    await repos.deck.commit(deck.with_slide(index, Slide(id=slide_id, html=EDITED)))


async def failing_p2(brief: SlideBrief) -> WrittenSlide:
    if brief.slide_id == "p2":
        raise RuntimeError
    return await written(brief)


async def test_cancel_drops_what_would_start_the_writers_again(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    jobs = make_jobs(stores, repositories, fake_writer(Gate().write))
    await spawn(jobs)
    await stores.inbox.post("demo", ORCHESTRATOR, key="r", body="p1 failed: x")
    await stores.inbox.post("demo", "writer:p1", key="w", body="old words")
    await jobs.ask("demo", "Which year?", options=[], slide_id="p1")

    await jobs.cancel("demo")

    assert await stores.inbox.pending("demo", ORCHESTRATOR) == []
    assert await stores.inbox.pending("demo", "writer:p1") == []
    assert await jobs.questions("demo") == []
    with pytest.raises(RunCancelledError):  # a woken turn has no words of the user
        await spawn(jobs, SpawnOrder())
    await spawn(jobs)  # the user asks again
    await jobs.cancel("demo")


@pytest.mark.parametrize("order", [SpawnOrder(), SpawnOrder(slide_ids=[])])
async def test_a_woken_turn_cannot_draw_the_whole_deck_again(
    stores: JobStores, repositories: ProjectRepositories, project: Repos, order: SpawnOrder
) -> None:
    await project.deck.save(deck_of("p1", "p2", "p3"))
    writer = fake_writer()
    jobs = make_jobs(stores, repositories, writer)

    with pytest.raises(UnaskedRedrawError):
        await spawn(jobs, order)

    assert asked(writer) == []


async def test_a_change_asked_after_a_hand_edit_during_a_run_is_applied(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    await project.deck.save(deck_of("p1", "p2", "p3"))
    gate = Gate()
    writer = fake_writer(gate.write)
    jobs = make_jobs(stores, repositories, writer)
    await spawn(jobs, SpawnOrder(slide_ids=["p2"]))
    await edit(project, "p1")

    await spawn(jobs, SpawnOrder(slide_ids=["p1"], instruction="red"))
    await until(lambda: "p1" in asked(writer))
    gate.opened.set()
    run = await finished(jobs)

    assert briefs(writer, "p1")[0].current_html == EDITED
    assert (run.kept, (await htmls(project))["p1"]) == ([], NEW)


async def test_a_steer_after_a_hand_edit_changes_the_edited_slide(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    await project.deck.save(deck_of("p1", "p2", "p3"))
    gate = Gate()

    async def wait_for_p2(brief: SlideBrief) -> WrittenSlide:
        return await (gate.write(brief) if brief.slide_id == "p2" else written(brief))

    writer = fake_writer(wait_for_p2)
    jobs = make_jobs(stores, repositories, writer)
    await spawn(jobs, SpawnOrder(slide_ids=["p1", "p2"]))
    await until(lambda: len(asked(writer)) == 2)
    await asyncio.sleep(0.05)  # p1 is written, not merged
    await edit(project, "p1")

    await jobs.steer("demo", "Shorter", ["p1"], restart=False, key="s")
    await until(lambda: asked(writer).count("p1") == 2)
    gate.opened.set()
    run = await finished(jobs)

    assert briefs(writer, "p1")[1].current_html == EDITED
    assert (run.kept, (await htmls(project))["p1"]) == ([], NEW)


async def test_a_slide_can_be_rewritten_during_the_first_build(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    gate = Gate()
    writer = fake_writer(gate.write)
    jobs = make_jobs(stores, repositories, writer)
    await spawn(jobs)
    await until(lambda: len(asked(writer)) == 2)

    await spawn(jobs, SpawnOrder(slide_ids=["p1"], instruction="red", request="Make p1 red"))
    await until(lambda: asked(writer).count("p1") == 2)
    gate.opened.set()
    await finished(jobs)

    again = briefs(writer, "p1")[1]
    assert (again.instruction, again.messages) == ("red", [REQUEST, "Make p1 red"])
    assert list(await htmls(project)) == ["p1", "p2", "p3"]


async def test_the_words_are_saved_before_they_are_acked(
    stores: JobStores,
    repositories: ProjectRepositories,
    project: Repos,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ack = InboxRepository.ack
    saved: list[list[str]] = []

    async def spy(self: InboxRepository, ids: list[int]) -> None:
        words = {m.id for m in await self.pending("demo", "writer:p1")}
        if words & set(ids):
            run = await stores.runs.latest("demo")
            assert run is not None
            saved.append(run.slides[0].messages)
        await ack(self, ids)

    await project.deck.save(deck_of("p1", "p2", "p3"))
    await stores.inbox.post("demo", "writer:p1", key="w", body="In English")
    monkeypatch.setattr(InboxRepository, "ack", spy)
    jobs = make_jobs(stores, repositories, fake_writer())

    await spawn(jobs, SpawnOrder(slide_ids=["p1"]))
    await finished(jobs)

    assert saved == [["In English"]]


async def test_words_that_come_while_a_slide_is_settled_are_read(
    stores: JobStores,
    repositories: ProjectRepositories,
    project: Repos,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settle = SlideAttempt._settle
    late = ["late words"]

    async def with_late_words(self: SlideAttempt, task: object, slide: WrittenSlide) -> None:
        if late:
            await stores.inbox.post("demo", "writer:p1", key="late", body=late.pop())
        await settle(self, task, slide)  # type: ignore[arg-type]

    monkeypatch.setattr(SlideAttempt, "_settle", with_late_words)
    await project.deck.save(deck_of("p1", "p2", "p3"))
    writer = fake_writer()
    jobs = make_jobs(stores, repositories, writer)

    await spawn(jobs, SpawnOrder(slide_ids=["p1"]))
    await finished(jobs)

    assert [b.messages for b in briefs(writer, "p1")] == [[], ["late words"]]
    assert await stores.inbox.pending("demo", "writer:p1") == []


async def test_waiting_to_try_again_is_not_silence(
    stores: JobStores,
    repositories: ProjectRepositories,
    project: Repos,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = 0.0

    async def down(brief: SlideBrief, *, beat: object, **_: object) -> WrittenSlide:
        beat()  # type: ignore[operator]
        raise APIConnectionError(request=httpx.Request("POST", "http://x"))

    monkeypatch.setattr(limits, "FIRST_RETRY_SECONDS", limits.Cap(30.0, "test"))
    writer = fake_writer()
    writer.write.side_effect = down
    jobs = DeckJobs(
        stores,
        repositories,
        writer,
        {"demo": asyncio.Lock()},
        limits=RunLimits(retry_seconds=60, run_tokens=10**9, task_tokens=10**9),
        clock=lambda: now,
    )
    await project.deck.save(deck_of("p1", "p2", "p3"))
    await spawn(jobs, SpawnOrder(slide_ids=["p1"]))
    await until(lambda: writer.write.call_count == 1)
    await asyncio.sleep(0.05)

    now = 500.0
    await jobs.tick()

    run = await jobs._pool.current("demo")
    assert run is not None
    assert run.slides[0].stalls == 0
    await jobs.shutdown()


async def test_a_writer_that_no_longer_beats_is_not_stalled(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    jobs = make_jobs(stores, repositories, fake_writer(Gate().write))
    await spawn(jobs)
    worker = jobs._pool.worker("demo")
    assert worker is not None

    await worker.stall("p1")  # it was in the list of the ticker, but finished its call

    assert worker.run.slides[0].stalls == 0
    await jobs.shutdown()


async def test_a_retry_counts_the_tokens_of_the_run_from_zero(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    jobs = make_jobs(stores, repositories, fake_writer(failing_p2))
    await spawn(jobs)
    run = await finished(jobs)
    run.tokens = 10**12
    await stores.runs.save(run)

    again = make_jobs(stores, repositories, fake_writer(), run_tokens=100)
    await again.retry("demo")
    run = await finished(again)

    assert (run.tokens, run.held) == (0, [])


async def test_chrome_failing_at_the_theme_check_does_not_fail_the_run(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    gate = Gate()
    writer = fake_writer(gate.write)
    writer.checker.check_all.side_effect = ChromeFailedError("gone")
    jobs = make_jobs(stores, repositories, writer)
    await spawn(jobs)
    plan = await project.plan.get()
    await project.plan.commit(plan.add_meta("theme", "orange"))

    gate.opened.set()
    await finished(jobs)

    assert "not checked in the new theme" in "".join((await jobs.reports("demo")).values())


async def test_a_command_that_always_fails_is_dropped_and_reported(
    stores: JobStores,
    repositories: ProjectRepositories,
    project: Repos,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def broken(*_: object) -> None:
        raise OSError

    jobs = make_jobs(stores, repositories, fake_writer())
    monkeypatch.setattr(jobs._commands, "_apply_spawn", broken)
    await stores.inbox.post("demo", JOBS, key="bad", body='{"kind": "spawn"}')

    await jobs.resume()  # it goes on

    assert await stores.inbox.pending("demo", JOBS) == []
    assert list((await jobs.reports("demo")).values()) == [
        "deck failed: the spawn command did not run"
    ]
    await jobs.cancel("demo")  # and Cancel is not blocked
    await jobs.shutdown()


@pytest.mark.parametrize("how", ["respawn", "close"])
async def test_the_questions_of_a_slide_close_with_its_task(
    stores: JobStores, repositories: ProjectRepositories, project: Repos, how: str
) -> None:
    jobs = make_jobs(stores, repositories, fake_writer(failing_p2))
    await spawn(jobs)
    await finished(jobs)
    await jobs.ask("demo", "About p2?", options=[], slide_id="p2")
    await jobs.ask("demo", "About the deck?", options=[])

    if how == "respawn":
        await spawn(jobs, SpawnOrder(slide_ids=["p2"]))
        await finished(jobs)
    else:
        await jobs.close_tasks("demo", ["p2"], key="c")

    assert [q.text for q in await jobs.questions("demo")] == ["About the deck?"]


async def test_naming_the_slides_of_the_first_build_builds_the_deck(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    jobs = make_jobs(stores, repositories, fake_writer(written))

    await spawn(jobs, SpawnOrder(slide_ids=["p1"], request="Build the slides"))
    run = await finished(jobs)

    assert run.full
    assert list(await htmls(project)) == [s.slide_id for s in run.slides]
    assert len(run.slides) > 1


async def test_a_rebuild_leaves_the_slides_that_the_user_edited(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    deck = deck_of("p1", "p2", "p3")
    mine = Slide(id="p2", html=SECTION.replace(">T<", ">mine<"), edited=True)
    await project.deck.save(deck.with_slide(1, mine))
    writer = fake_writer()
    jobs = make_jobs(stores, repositories, writer)

    await spawn(jobs)
    await finished(jobs)

    assert sorted(asked(writer)) == ["p1", "p3"]
    assert (await project.deck.get()).slide("p2") == mine

    await spawn(jobs, SpawnOrder(slide_ids=["p2"], instruction="shorter", request=REQUEST))
    await finished(jobs)

    rewritten = (await project.deck.get()).slide("p2")
    assert rewritten is not None and rewritten.html == NEW
    assert rewritten.edited  # it still holds the work of the user: a rebuild leaves it


async def edit_by_hand(repos: Repos, slide_id: str) -> Slide:
    """The user changes a slide and saves it."""
    deck = await repos.deck.get()
    index = deck.index_of(slide_id)
    assert index is not None
    mine = Slide(id=slide_id, html=SECTION.replace(">T<", ">mine<"), edited=True)
    await repos.deck.commit(deck.with_slide(index, mine))
    return mine


async def test_a_rewrite_that_fails_during_a_rebuild_leaves_the_edited_slide(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    release = asyncio.Event()

    async def fail_p2(brief: SlideBrief) -> WrittenSlide:
        if brief.slide_id != "p2":
            await release.wait()
        return await failing_p2(brief)

    await project.deck.save(deck_of("p1", "p2", "p3"))
    mine = await edit_by_hand(project, "p2")
    jobs = make_jobs(stores, repositories, fake_writer(fail_p2))
    await spawn(jobs)
    await spawn(jobs, SpawnOrder(slide_ids=["p2"], instruction="shorter", request=REQUEST))
    release.set()
    await finished(jobs)

    assert (await project.deck.get()).slide("p2") == mine


async def test_a_retry_leaves_a_slide_that_was_edited_after_the_failure(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    await project.deck.save(deck_of("p1", "p2", "p3"))
    writer = fake_writer(failing_p2)
    jobs = make_jobs(stores, repositories, writer)
    await spawn(jobs, SpawnOrder(slide_ids=["p2"], instruction="shorter"))
    await finished(jobs)
    mine = await edit_by_hand(project, "p2")
    calls = len(asked(writer))

    await jobs.retry("demo")
    run = await finished(jobs)

    assert (await project.deck.get()).slide("p2") == mine
    assert len(asked(writer)) == calls and run.held == []


async def test_a_rebuild_forgets_the_hold_of_a_slide_that_the_user_fixed(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    jobs = make_jobs(stores, repositories, fake_writer(failing_p2))
    await spawn(jobs)
    await finished(jobs)
    mine = await edit_by_hand(project, "p2")

    await spawn(jobs)
    run = await finished(jobs)

    assert run.held == []
    assert (await project.deck.get()).slide("p2") == mine


@pytest.mark.parametrize(
    "order",
    [
        SpawnOrder(slide_ids=["p1", "p2", "p3"], request=REQUEST),  # no word on what to change
        SpawnOrder(slide_ids=["p2"], instruction="shorter"),  # a turn without the user
        SpawnOrder(slide_ids=["p1", "p2", "p3"], instruction="rebuild", request=REQUEST),
    ],
)
async def test_naming_an_edited_slide_is_not_enough_to_write_over_it(
    stores: JobStores, repositories: ProjectRepositories, project: Repos, order: SpawnOrder
) -> None:
    await project.deck.save(deck_of("p1", "p2", "p3"))
    mine = await edit_by_hand(project, "p2")
    writer = fake_writer()
    jobs = make_jobs(stores, repositories, writer)

    await spawn(jobs, order)
    await finished(jobs)

    assert "p2" not in asked(writer)
    assert (await project.deck.get()).slide("p2") == mine


@pytest.mark.parametrize("named", [[], ["p1", "p2"]])  # no slide, or every slide of the run
async def test_a_steer_for_all_slides_leaves_a_slide_edited_during_the_run(
    stores: JobStores, repositories: ProjectRepositories, project: Repos, named: list[str]
) -> None:
    await project.deck.save(deck_of("p1", "p2", "p3"))
    gate = Gate()

    async def wait_for_p2(brief: SlideBrief) -> WrittenSlide:
        return await (gate.write(brief) if brief.slide_id == "p2" else written(brief))

    writer = fake_writer(wait_for_p2)
    jobs = make_jobs(stores, repositories, writer)
    await spawn(jobs, SpawnOrder(slide_ids=["p1", "p2"]))
    await until(lambda: len(asked(writer)) == 2)
    await asyncio.sleep(0.05)  # p1 is written, not merged
    await edit(project, "p1")

    said = await jobs.steer("demo", "Shorter", named, restart=False, key="s")
    gate.opened.set()
    await finished(jobs)

    assert said == (["p2"], ["p1"])
    assert (await htmls(project))["p1"] == EDITED


@pytest.mark.parametrize("named", [[], ["p1"]])
async def test_a_steer_after_a_retry_does_not_lose_a_hand_edit(
    stores: JobStores, repositories: ProjectRepositories, project: Repos, named: list[str]
) -> None:
    async def fail_p3(brief: SlideBrief) -> WrittenSlide:
        if brief.slide_id == "p3":
            raise RuntimeError
        return await written(brief)

    jobs = make_jobs(stores, repositories, fake_writer(fail_p3))
    await spawn(jobs)
    await finished(jobs)
    mine = await edit_by_hand(project, "p1")

    gate = Gate()

    async def p3_waits(brief: SlideBrief) -> WrittenSlide:
        return await (gate.write(brief) if brief.slide_id == "p3" else written(brief))

    writer = fake_writer(p3_waits)
    again = make_jobs(stores, repositories, writer)
    await again.retry("demo")
    await until(lambda: asked(writer) == ["p3"])
    await again.steer("demo", "Shorter", named, restart=False, key="s")
    gate.opened.set()
    await finished(again)

    if named:  # the user named it: the change starts from their slide
        assert briefs(writer, "p1")[-1].current_html == mine.html
    else:
        assert (await project.deck.get()).slide("p1") == mine
