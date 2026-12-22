import json
from unittest.mock import AsyncMock, create_autospec

from agents import RunConfig, Runner
from agents.testing import ScriptedModel, assistant_message, function_call

from decks.agents.context import DeckRuns, ProjectContext
from decks.agents.deck.factories import build_deck_agent
from decks.agents.deck.models import SpawnOrder
from decks.agents.exceptions import PlanNotApprovedError
from decks.models.plan import Plan
from decks.models.slides import Deck, Slide
from decks.repos import Repos
from decks.slides.models import Issue
from tests.agents.conftest import make_context, make_writer
from tests.agents.deck.conftest import SECTION


async def run_tool(ctx: ProjectContext, name: str, arguments: dict[str, object]) -> list[object]:
    script = ScriptedModel(
        [[function_call(name, arguments, call_id="c1")], [assistant_message("done")]]
    )
    result = await Runner.run(
        build_deck_agent(),
        "go",
        context=ctx,
        run_config=RunConfig(model=script, tracing_disabled=True),
    )
    return [i.output for i in result.new_items if i.type == "tool_call_output_item"]


def fake_runs() -> DeckRuns:
    runs = create_autospec(DeckRuns, instance=True)
    runs.spawn.return_value = "r1"
    runs.state.return_value = {"p1": "done"}
    runs.steer.return_value = ["p1"]
    return runs


def arguments(**given: object) -> dict[str, object]:
    """Every argument of the tool: its schema is strict."""
    return {"slide_ids": None, "instruction": "", "new_slides": None, "after_id": None} | given


def test_the_deck_agent_has_only_the_orchestration_tools() -> None:  # FR-11
    assert [t.name for t in build_deck_agent().tools] == [
        "spawn_writer",
        "steer",
        "set_theme",
        "status",
        "ask_user",
        "close",
    ]


async def test_spawn_writer_orders_the_writers_with_the_words_of_the_user(repos: Repos) -> None:
    runs = fake_runs()
    ctx = make_context(repos, jobs=runs)
    ctx.request = "Make the deck"

    [output] = await run_tool(ctx, "spawn_writer", arguments())

    assert output == "started, run r1"
    runs.spawn.assert_awaited_once_with("demo", SpawnOrder(request="Make the deck"), key="c1")


async def test_spawn_writer_tells_why_it_cannot_start(repos: Repos) -> None:
    runs = fake_runs()
    runs.spawn.side_effect = PlanNotApprovedError

    [output] = await run_tool(make_context(repos, jobs=runs), "spawn_writer", arguments())

    assert output == "the plan is not approved"


async def test_steer_passes_on_the_message_of_the_user(repos: Repos) -> None:
    runs = fake_runs()
    ctx = make_context(repos, jobs=runs)
    ctx.request = "Shorter, please"

    await run_tool(ctx, "steer", {"slide_ids": None, "restart": True})

    runs.steer.assert_awaited_once_with("demo", "Shorter, please", [], restart=True, key="c1")


async def test_steer_needs_a_message_of_the_user(repos: Repos) -> None:
    runs = fake_runs()

    [output] = await run_tool(
        make_context(repos, jobs=runs), "steer", {"slide_ids": None, "restart": False}
    )

    assert "no message" in str(output)
    runs.steer.assert_not_awaited()


async def test_status_has_the_tasks_the_layout_and_the_html(repos: Repos) -> None:
    await repos.deck.save(
        Deck(theme="green", slides=[Slide(id="p1", html=SECTION), Slide(id="p2", html=SECTION)])
    )
    writer = make_writer()
    writer.checker.check_all = AsyncMock(return_value=[[Issue(code="text-overflow", message="x")]])
    ctx = make_context(repos, writer=writer, jobs=fake_runs())

    [output] = await run_tool(ctx, "status", {"slide_id": "p2"})

    report = json.loads(str(output))
    assert (report["tasks"], report["html"]) == ({"p1": "done"}, SECTION)
    assert [(i["slide_id"], i["code"]) for i in report["check"]["issues"]] == [
        ("p2", "text-overflow")
    ]


async def test_status_names_a_missing_slide(repos: Repos) -> None:
    await repos.deck.save(Deck(theme="green", slides=[Slide(id="p1", html=SECTION)]))

    [output] = await run_tool(make_context(repos, jobs=fake_runs()), "status", {"slide_id": "p9"})

    assert output == "slide p9 does not exist"


async def test_ask_user_and_close_go_to_the_runs(repos: Repos, plan: Plan) -> None:
    runs = fake_runs()
    ctx = make_context(repos, jobs=runs)

    await run_tool(ctx, "ask_user", {"question": "Which year?", "options": None, "slide_id": "p1"})
    await run_tool(ctx, "close", {"slide_ids": ["p1"]})

    runs.ask.assert_awaited_once_with("demo", "Which year?", options=[], slide_id="p1")
    runs.close_tasks.assert_awaited_once_with("demo", ["p1"], key="c1")


async def test_spawn_writer_says_which_edited_slides_a_rebuild_keeps(repos: Repos) -> None:
    slides = [Slide(id="p1", html="<section></section>", edited=True)]
    await repos.deck.save(Deck(theme="green", slides=slides))

    [output] = await run_tool(make_context(repos, jobs=fake_runs()), "spawn_writer", arguments())

    assert output == "started, run r1; kept as the user edited them: p1"
