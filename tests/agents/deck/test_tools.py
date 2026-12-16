import json
from unittest.mock import AsyncMock

from agents import RunConfig, Runner
from agents.testing import ScriptedModel, assistant_message, function_call

from decks.agents.context import ProjectContext
from decks.agents.deck.factories import build_deck_agent
from decks.agents.deck.models import WrittenSlide
from decks.agents.deck.tools import DECK_TOOLS
from decks.models.plan import Plan
from decks.models.slides import Deck, Slide
from decks.repos import Repos
from decks.slides.models import Issue, SlideHtml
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


def test_the_deck_agent_has_only_slide_tools() -> None:
    assert [t.name for t in DECK_TOOLS] == [
        "generate_deck",
        "rewrite_slide",
        "add_slides",
        "read_slide",
        "check_deck",
    ]


async def test_generate_deck_returns_the_report(repos: Repos, plan: Plan) -> None:
    await repos.plan.save(plan)
    writer = make_writer()
    writer.write = AsyncMock(return_value=WrittenSlide(html=SlideHtml(text=SECTION)))
    ctx = make_context(repos, writer=writer)

    [output] = await run_tool(ctx, "generate_deck", {})

    report = json.loads(str(output))
    assert (report["built"], report["failed"]) == (2, [])
    assert len((await repos.deck.get()).slides) == 2


async def test_generate_deck_refuses_a_plan_that_is_not_approved(repos: Repos, plan: Plan) -> None:
    await repos.plan.save(plan.model_copy(update={"approved": False}))
    ctx = make_context(repos)

    [output] = await run_tool(ctx, "generate_deck", {})

    assert output == "the plan is not approved"


async def test_rewrite_slide_returns_the_remaining_issues(repos: Repos, plan: Plan) -> None:
    await repos.plan.save(plan)
    await repos.deck.save(Deck(theme="green", slides=[Slide(id="p1", html=SECTION)]))
    writer = make_writer()
    issue = Issue(code="visual", message="arrow missing")
    writer.write = AsyncMock(
        return_value=WrittenSlide(html=SlideHtml(text=SECTION), issues=[issue])
    )
    ctx = make_context(repos, writer=writer)

    [output] = await run_tool(ctx, "rewrite_slide", {"slide_id": "p1", "instruction": "x"})

    report = json.loads(str(output))
    assert report["ok"] is False
    assert report["issues"][0]["slide_id"] == "p1"


async def test_add_slides_adds_the_slides_and_returns_the_report(repos: Repos, plan: Plan) -> None:
    await repos.plan.save(plan)
    await repos.deck.save(
        Deck(theme="green", slides=[Slide(id="p1", html=SECTION), Slide(id="p2", html=SECTION)])
    )
    writer = make_writer()
    writer.write = AsyncMock(return_value=WrittenSlide(html=SlideHtml(text=SECTION)))
    ctx = make_context(repos, writer=writer)
    slide = {"purpose": "close", "title": "Thanks", "content": {"summary": "Bye."}}

    [output] = await run_tool(ctx, "add_slides", {"slides": [slide]})

    report = json.loads(str(output))
    assert (report["built"], report["failed"]) == (1, [])
    assert [s.id for s in (await repos.deck.get()).slides] == ["p1", "p2", "p3"]


async def test_add_slides_needs_at_least_one_slide(repos: Repos, plan: Plan) -> None:
    await repos.plan.save(plan)
    ctx = make_context(repos)

    [output] = await run_tool(ctx, "add_slides", {"slides": []})

    assert "slides" in str(output)
    assert len((await repos.plan.get()).slides) == 2


async def test_read_slide_returns_the_html(repos: Repos) -> None:
    await repos.deck.save(Deck(theme="green", slides=[Slide(id="p1", html=SECTION)]))

    [output] = await run_tool(make_context(repos), "read_slide", {"slide_id": "p1"})

    assert json.loads(str(output)) == {"slide_id": "p1", "html": SECTION}


async def test_read_slide_names_a_missing_slide(repos: Repos) -> None:
    await repos.deck.save(Deck(theme="green", slides=[Slide(id="p1", html=SECTION)]))

    [output] = await run_tool(make_context(repos), "read_slide", {"slide_id": "p9"})

    assert output == "slide p9 does not exist"


async def test_check_deck_reports_the_issues_of_each_slide(repos: Repos) -> None:
    await repos.deck.save(
        Deck(theme="green", slides=[Slide(id="p1", html=SECTION), Slide(id="p2", html=SECTION)])
    )
    writer = make_writer()
    writer.checker.check_all = AsyncMock(
        return_value=[[], [Issue(code="text-overflow", message="cut")]]
    )
    ctx = make_context(repos, writer=writer)

    [output] = await run_tool(ctx, "check_deck", {})

    report = json.loads(str(output))
    assert report["ok"] is False
    assert [(i["slide_id"], i["code"]) for i in report["issues"]] == [("p2", "text-overflow")]
