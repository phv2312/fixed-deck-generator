import asyncio
from collections import defaultdict
from typing import cast
from uuid import uuid4

from agents import RunConfig
from agents.items import TResponseInputItem
from agents.testing import ScriptedModel, assistant_message, function_call

from decks import limits
from decks.agents.deck.models import SlideBrief, WrittenSlide
from decks.agents.deck.services.state import DeckState
from decks.api.chat.models import ChatTranscript
from decks.jobs.models import ORCHESTRATOR
from decks.jobs.orchestrator import Orchestrator
from decks.jobs.repos import JobStores
from decks.jobs.services import DeckJobs
from decks.models.slides import Deck, Slide
from decks.repos import ProjectRepositories, Repos
from decks.slides.models import Issue, SlideHtml
from tests.agents.conftest import make_context, make_runner
from tests.agents.deck.conftest import SECTION
from tests.jobs.conftest import NEW, briefs, fake_writer, finished, make_jobs, until

ARGUMENTS = '{"slide_ids": null, "instruction": "", "new_slides": null, "after_id": null}'


def developer_notes(model: ScriptedModel) -> list[str]:
    """The deck state messages that the last model call got, oldest first."""
    items = cast(list[dict[str, str]], model.calls[-1].input)
    return [i["content"] for i in items if i.get("role") == "developer"]


def replies(count: int) -> ScriptedModel:
    return ScriptedModel([[assistant_message(f"reply {i}")] for i in range(count)])


async def chat(model: ScriptedModel, repos: Repos, jobs: DeckJobs, query: str) -> None:
    runner = make_runner(RunConfig(model=model, tracing_disabled=True))
    async for _ in await runner.start(query, make_context(repos, jobs=jobs)):
        pass


def make_orchestrator(
    model: ScriptedModel,
    stores: JobStores,
    repositories: ProjectRepositories,
    locks: defaultdict[str, asyncio.Lock],
) -> Orchestrator:
    run_config = RunConfig(model=model, tracing_disabled=True)
    writer = fake_writer()
    return Orchestrator(
        make_runner(run_config),
        make_jobs(stores, repositories, writer),
        stores.inbox,
        repositories,
        writer=writer,
        run_config=run_config,
        locks=locks,
    )


async def report(stores: JobStores, key: str) -> None:
    await stores.inbox.post("demo", ORCHESTRATOR, key=key, body="p2 failed: no figures")


async def test_the_next_turn_gets_only_what_changed_and_a_new_session_all(  # FR-18
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    model = replies(3)
    jobs = make_jobs(stores, repositories, fake_writer())

    await chat(model, project, jobs, "one")
    [full] = developer_notes(model)
    assert full.startswith("[deck state]")
    assert all(f"p{i}: Slide {i}" in full for i in (1, 2, 3))

    await project.plan.remove_slide("p2")
    await chat(model, project, jobs, "two")
    _, changes = developer_notes(model)
    assert changes == "[deck state changes]\np2: removed"

    await project.chat.clear_session()
    await chat(model, project, jobs, "three")
    [again] = developer_notes(model)
    assert again.startswith("[deck state]") and "p1: Slide 1" in again


def test_a_reports_only_note_holds_no_state_and_removed_is_said_once() -> None:
    history: list[TResponseInputItem] = []

    def send(state: dict[str, str], reports: list[str]) -> str | None:
        note = DeckState(history).note(state, reports)
        if note is not None:
            history.append({"role": "developer", "content": note})
        return note

    send({"p1": "done", "p2": "done"}, [])
    assert send({"p1": "done", "p2": "done"}, ["p1 failed: x"]) == "[reports]\np1 failed: x"
    assert send({"p1": "done", "p2": "done"}, []) is None
    assert send({"p1": "done"}, []) == "[deck state changes]\np2: removed"
    assert send({"p1": "done"}, []) is None


def test_nothing_new_sends_nothing() -> None:  # FR-18
    state = {"p1": "done"}
    note = DeckState([]).note(state, [])
    history = [{"role": "developer", "content": note}]

    assert DeckState(history).note(state, []) is None
    assert DeckState(history).note({"p1": "held"}, ["r"]) == (
        "[deck state changes]\np1: held\n[reports]\nr"
    )


async def test_a_report_wakes_a_turn_without_a_user_message(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    model = replies(1)
    locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
    orchestrator = make_orchestrator(model, stores, repositories, locks)
    await report(stores, "a")

    async with locks["demo"]:  # a chat turn runs
        orchestrator.schedule("demo")
        await asyncio.sleep(0.05)
        assert model.calls == ()
        assert orchestrator.busy("demo")
    await until(lambda: not orchestrator.busy("demo"))

    assert developer_notes(model)[0].endswith("[reports]\np2 failed: no figures")
    assert await stores.inbox.pending("demo", ORCHESTRATOR) == []
    messages = ChatTranscript(await project.chat.get_items()).messages
    assert [(m.role, m.text) for m in messages] == [("assistant", "reply 0")]


async def test_the_orchestrator_stops_waking_on_its_own(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    model = replies(limits.ORCHESTRATOR_WAKES.value + 1)
    orchestrator = make_orchestrator(model, stores, repositories, defaultdict(asyncio.Lock))

    for number in range(limits.ORCHESTRATOR_WAKES.value + 1):
        await report(stores, str(number))
        orchestrator.schedule("demo")
        await until(lambda: not orchestrator.busy("demo"))

    assert len(model.calls) == limits.ORCHESTRATOR_WAKES.value
    assert len(await stores.inbox.pending("demo", ORCHESTRATOR)) == 1  # for the next user turn

    await stores.inbox.set_wakes("demo", 0)  # the user said something
    orchestrator.schedule("demo")
    await until(lambda: not orchestrator.busy("demo"))
    assert await stores.inbox.pending("demo", ORCHESTRATOR) == []


def spawning(**given: object) -> list[object]:
    empty = {"slide_ids": None, "instruction": "", "new_slides": None, "after_id": None}
    return [function_call("spawn_writer", empty | given, call_id=uuid4().hex)]


async def test_the_orchestrator_reads_the_report_of_a_generation_and_fixes_it(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    model = ScriptedModel(
        [
            spawning(),
            [assistant_message("started")],
            spawning(slide_ids=["p2"], instruction="fix the overflow"),
            [assistant_message("fixing")],
        ]
    )

    async def overflow_once(brief: SlideBrief) -> WrittenSlide:
        bad = brief.slide_id == "p2" and not brief.instruction
        issues = [Issue(code="text-overflow", message="cut")] if bad else []
        return WrittenSlide(html=SlideHtml(text=NEW), issues=issues)

    writer = fake_writer(overflow_once)
    run_config = RunConfig(model=model, tracing_disabled=True)
    runner = make_runner(run_config)
    locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
    jobs = make_jobs(stores, repositories, writer, wake=lambda pid: orchestrator.schedule(pid))
    orchestrator = Orchestrator(
        runner,
        jobs,
        stores.inbox,
        repositories,
        writer=writer,
        run_config=run_config,
        locks=locks,
    )

    await chat(model, project, jobs, "Make the deck")
    await until(lambda: len(model.calls) == 4 and not orchestrator.busy("demo"))
    await finished(jobs)

    assert briefs(writer, "p2")[-1].instruction == "fix the overflow"
    assert briefs(writer, "p2")[-1].messages == ["Make the deck"]
    assert await jobs.reports("demo") == {}


async def test_a_failed_turn_keeps_the_report(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    model = ScriptedModel([])
    orchestrator = make_orchestrator(model, stores, repositories, defaultdict(asyncio.Lock))
    await report(stores, "a")

    orchestrator.schedule("demo")
    await until(lambda: not orchestrator.busy("demo"))

    assert len(await stores.inbox.pending("demo", ORCHESTRATOR)) == 1


async def test_an_answer_of_the_user_can_order_every_slide_again(
    stores: JobStores, repositories: ProjectRepositories, project: Repos
) -> None:
    slides = [Slide(id=f"p{i}", html=SECTION) for i in (1, 2, 3)]
    await project.deck.save(Deck(theme="green", slides=slides))
    spawn = function_call("spawn_writer", ARGUMENTS, call_id="c1")
    model = ScriptedModel([[spawn], [assistant_message("started")]])
    orchestrator = make_orchestrator(model, stores, repositories, defaultdict(asyncio.Lock))
    jobs = make_jobs(stores, repositories, fake_writer())
    await jobs.ask("demo", "Draw every slide again?", options=["Yes", "No"])
    [question] = await jobs.questions("demo")
    await jobs.answer("demo", question.id, "Yes")

    orchestrator.schedule("demo")
    await until(lambda: not orchestrator.busy("demo"))

    run = await stores.runs.latest("demo")
    assert run is not None and [t.slide_id for t in run.slides] == ["p1", "p2", "p3"]
