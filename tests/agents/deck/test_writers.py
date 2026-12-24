import asyncio
from unittest.mock import AsyncMock

import pytest
from pydantic_ai_harness.sub_agents import DelegationTasks

from decks import limits
from decks.models.plan import Plan
from decks.repos import Repos
from decks.repos.exceptions import TokenBudgetExceededError
from decks.slides.models import Issue
from tests.agents.conftest import (
    make_checker,
    make_context,
    make_runner,
    make_writer,
    stream_turn,
)
from tests.agents.deck.conftest import BAD, SECTION
from tests.agents.scripted import FunctionCall, ScriptedModel, function_call


def save(slide_id: str, html: str, call_id: str) -> list[FunctionCall]:
    arguments = {"slide_id": slide_id, "html": html}
    return [function_call("save_slide", arguments, call_id=call_id)]


async def test_a_delegated_writer_saves_its_slide(repos: Repos, plan: Plan) -> None:
    await repos.plan.save(plan)
    task = {"agent_name": "slide-writer", "task": "Write slide p1."}
    deck = ScriptedModel([[function_call("delegate_task", task, call_id="d1")], "writing"])
    writer = ScriptedModel([save("p1", SECTION, "s1")])

    async with DelegationTasks().opened() as tasks:
        runner = make_runner(deck, writer=writer, tasks=tasks)
        async for _ in await stream_turn(runner, repos, "write the deck"):
            pass
        async with asyncio.timeout(5):
            while tasks.running_count(repos.project_id):
                await asyncio.sleep(0.01)

    saved = await repos.deck.get()
    assert [s.id for s in saved.slides] == ["p1"]
    assert await repos.project.phase() == "generated"


async def test_a_slide_with_an_error_goes_back_to_the_writer(repos: Repos, plan: Plan) -> None:
    await repos.plan.save(plan)
    checker = make_checker()
    checker.check_all = AsyncMock(side_effect=[[[Issue(code="overflow", message="m")]], [[]]])
    model = ScriptedModel([save("p1", BAD, "s1"), save("p1", SECTION, "s2")])

    await make_writer(model).run("Write slide p1.", deps=make_context(repos, checker))

    model.assert_complete()
    assert (await repos.deck.get()).slides[0].html == SECTION


async def test_the_last_try_is_saved_with_its_problems(repos: Repos, plan: Plan) -> None:
    await repos.plan.save(plan)
    checker = make_checker()
    checker.check_all = AsyncMock(return_value=[[Issue(code="overflow", message="too tall")]])
    model = ScriptedModel([save("p1", BAD, "s1"), save("p1", BAD, "s2")])

    result = await make_writer(model, attempts=2).run(
        "Write slide p1.", deps=make_context(repos, checker)
    )

    assert "too tall" in result.output
    assert (await repos.deck.get()).slides[0].html == BAD


async def test_the_slides_are_stored_in_the_order_of_the_plan(repos: Repos, plan: Plan) -> None:
    await repos.plan.save(plan)
    for slide_id in ("p2", "p1"):
        model = ScriptedModel([save(slide_id, SECTION, "s1")])
        await make_writer(model).run(f"Write {slide_id}.", deps=make_context(repos))

    assert [s.id for s in (await repos.deck.get()).slides] == ["p1", "p2"]


async def test_a_writer_stores_its_tokens(repos: Repos, plan: Plan) -> None:
    await repos.plan.save(plan)
    model = ScriptedModel([save("p1", SECTION, "s1")])

    await make_writer(model).run("Write slide p1.", deps=make_context(repos))

    assert (await repos.usage.get()).used.requests == 1


async def test_a_writer_does_not_start_without_budget(repos: Repos, plan: Plan) -> None:
    await repos.plan.save(plan)
    await repos.usage.set_budget(1)
    model = ScriptedModel([save("p1", SECTION, "s1")])
    await make_writer(ScriptedModel([save("p1", SECTION, "s0")])).run(
        "Write slide p1.", deps=make_context(repos)
    )

    with pytest.raises(TokenBudgetExceededError):
        await make_writer(model).run("Write slide p1.", deps=make_context(repos))


async def test_each_writer_has_its_own_request_limit(
    repos: Repos, plan: Plan, monkeypatch: pytest.MonkeyPatch
) -> None:
    await repos.plan.save(plan)
    monkeypatch.setattr(limits, "WRITER_TURNS", limits.Cap(1, "one request saves a slide"))
    calls = [
        function_call(
            "delegate_task", {"agent_name": "slide-writer", "task": f"Write slide {i}."}, call_id=i
        )
        for i in ("p1", "p2")
    ]
    deck = ScriptedModel([calls, "writing"])
    writer = ScriptedModel([save("p1", SECTION, "s1"), save("p2", SECTION, "s2")])

    async with DelegationTasks().opened() as tasks:
        runner = make_runner(deck, writer=writer, tasks=tasks)
        async for _ in await stream_turn(runner, repos, "write the deck"):
            pass
        async with asyncio.timeout(5):
            while tasks.running_count(repos.project_id):
                await asyncio.sleep(0.01)

    assert len((await repos.deck.get()).slides) == 2
    assert (await repos.usage.get()).used.requests == 4  # two of the deck agent, one each writer
