import json

import pytest
from agents import RunConfig, Runner
from agents.testing import ScriptedModel, assistant_message, function_call

from decks.agents.catalog import SlideCatalog
from decks.agents.context import ProjectContext
from decks.agents.exceptions import NoSlidesError
from decks.agents.interview.factories import build_interview_agent
from decks.agents.interview.services.advisor import PlanAdvisor
from decks.agents.interview.services.interview import InterviewService
from decks.models.plan import ContentBlock, PlannedSlideInput
from decks.repos import Repos
from tests.agents.conftest import make_context

REQUIRED = ["audience", "slide_count", "theme"]
VALUES = ["board", "2", "green"]


@pytest.fixture
def ctx(repos: Repos) -> ProjectContext:
    return make_context(repos)


def _slide(title: str, kind: str) -> PlannedSlideInput:
    return PlannedSlideInput(purpose="p", title=title, kind=kind, content=ContentBlock())


async def test_variety_advice_does_not_block_approval(ctx: ProjectContext) -> None:
    await InterviewService.from_context(ctx).set_metas(REQUIRED, VALUES)
    for kind in ("funnel", "flow", "matrix"):
        await InterviewService.from_context(ctx).add_slide(
            after_id=None, purpose="p", title=kind, kind=kind, content=ContentBlock()
        )
    plan = await InterviewService.from_context(ctx).read()
    assert len(PlanAdvisor.from_context(ctx).variety(plan)) == 1
    assert len(PlanAdvisor.from_context(ctx).variety(plan, complete=True)) == 3
    assert (await InterviewService.from_context(ctx).approve()).approved


async def test_variety_of_an_empty_plan(ctx: ProjectContext) -> None:
    assert (
        PlanAdvisor.from_context(ctx).variety(
            await InterviewService.from_context(ctx).read(), complete=True
        )
        == []
    )


async def test_next_action_follows_the_plan_state(ctx: ProjectContext) -> None:
    advisor = PlanAdvisor.from_context(ctx)
    assert "set_meta" in advisor.next_action(await InterviewService.from_context(ctx).read())
    plan = await InterviewService.from_context(ctx).set_metas(REQUIRED, VALUES)
    assert "add_plan_slides" in advisor.next_action(plan)
    plan = await InterviewService.from_context(ctx).add_slides(
        [_slide("A", "cover"), _slide("B", "cards")], after_id=None
    )
    action = advisor.next_action(plan)
    assert "closing slide" in action or "last slide" in action


async def test_final_check_stops_asking_after_two_revisions(ctx: ProjectContext) -> None:
    advisor = PlanAdvisor.from_context(ctx)
    interview = InterviewService.from_context(ctx)
    with pytest.raises(NoSlidesError):
        advisor.final_check(await interview.read(), 1)
    await interview.set_metas(REQUIRED, VALUES)
    plan = await interview.add_slides([_slide("A", "cover"), _slide("B", "compare")], after_id=None)
    first = advisor.final_check(plan, 1)
    assert not first.ok
    assert first.issues[0].slide_id == "p2"
    assert first.checks_remaining == 2
    assert advisor.final_check(plan, 2).checks_remaining == 1
    last = advisor.final_check(plan, 3)
    assert last.checks_remaining == 0
    assert last.next_action.startswith("Stop revising")
    plan = await interview.add_slides([_slide("End", "closing")], after_id=None)
    assert advisor.final_check(plan, 4).ok


async def test_view_carries_the_phase(ctx: ProjectContext) -> None:
    plan = await InterviewService.from_context(ctx).set_metas(["audience"], ["board"])
    view = PlanAdvisor.from_context(ctx).view(plan, "interviewing")
    assert (view.phase, view.missing) == ("interviewing", ["slide_count", "theme", "slides"])


async def test_view_lists_the_slides_and_the_next_step(ctx: ProjectContext) -> None:
    await InterviewService.from_context(ctx).set_metas(REQUIRED, VALUES)
    _, plan = await InterviewService.from_context(ctx).add_slide(
        after_id=None, purpose="open", title="Hi", kind="cover", content=ContentBlock()
    )
    view = PlanAdvisor.from_context(ctx).view(plan, "review")
    assert (view.phase, view.revision, len(view.slides)) == ("review", 2, 1)
    assert view.slides["p1"].startswith("p1 [cover] Hi")
    assert view.order_view.order == ["p1"]
    assert view.slide_view("p1").id == "p1"
    assert view.meta_view.theme == view.theme


async def test_final_check_tool_counts_the_checks_of_the_turn(ctx: ProjectContext) -> None:
    interview = InterviewService.from_context(ctx)
    await interview.set_metas(REQUIRED, VALUES)
    await interview.add_slides([_slide("A", "cover"), _slide("B", "compare")], after_id=None)
    calls = [[function_call("final_check", {}, call_id=f"c{i}")] for i in range(3)]
    script = ScriptedModel([*calls, [assistant_message("done")]])

    await Runner.run(
        build_interview_agent(SlideCatalog().prompt),
        "check",
        context=ctx,
        run_config=RunConfig(model=script, tracing_disabled=True),
    )

    assert ctx.plan_checks == 3
    remaining = [
        json.loads(item["output"])["checks_remaining"]
        for item in script.calls[-1].input
        if item.get("type") == "function_call_output"
    ]
    assert remaining == [2, 1, 0]
