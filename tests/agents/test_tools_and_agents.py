import json
from collections.abc import Callable

import pytest
from pydantic_ai import Tool
from pydantic_ai.messages import ToolReturnPart
from pydantic_ai_harness.sub_agents import DelegationTasks

from decks.agents.deck.tools import DECK_TOOLS
from decks.agents.interview.services.interview import InterviewService
from decks.agents.interview.tools import INTERVIEW_TOOLS
from decks.models.plan import Plan
from decks.repos import Repos
from tests.agents.conftest import make_context, make_runner, stream_turn
from tests.agents.scripted import ScriptedModel, function_call
from tests.conftest import phase_of

QUESTION = {
    "question": "Who is the audience?",
    "options": ["board", "team"],
    "allow_multiple": False,
    "free_text": True,
}


async def tool_outputs(repos: Repos) -> list[str]:
    conversation = await repos.conversation.load(repos.project_id)
    assert conversation is not None
    return [
        str(part.content)
        for message in conversation.messages
        for part in message.parts
        if isinstance(part, ToolReturnPart)
    ]


async def run(repos: Repos, model: ScriptedModel) -> list[str]:
    async with DelegationTasks().opened() as tasks:
        runner = make_runner(model, tasks=tasks)
        return [e.type async for e in await stream_turn(runner, repos, "go")]


@pytest.mark.parametrize("tool", [*INTERVIEW_TOOLS, *DECK_TOOLS], ids=lambda t: t.__name__)
def test_tool_schema_has_no_free_dict(tool: Callable[..., object]) -> None:
    schema = json.dumps(Tool(tool).function_schema.json_schema)

    assert '"additionalProperties": true' not in schema


async def test_interviewer_records_a_fact_and_replies(repos: Repos) -> None:
    model = ScriptedModel(
        [
            [function_call("set_meta", {"keys": ["audience"], "values": ["board"]}, call_id="c1")],
            "Noted. How many slides?",
        ]
    )

    await run(repos, model)

    model.assert_complete()
    assert (await InterviewService.from_context(make_context(repos)).read()).meta == {
        "audience": "board"
    }
    assert await phase_of(repos) == "interviewing"
    assert isinstance(json.loads((await tool_outputs(repos))[0]), dict)


async def test_question_ends_the_turn_and_emits_event(repos: Repos) -> None:
    model = ScriptedModel([[function_call("ask_user_question", QUESTION, call_id="c1")]])

    events = await run(repos, model)

    model.assert_complete()
    assert "question" in events


async def test_tool_failure_names_the_cause(repos: Repos) -> None:
    model = ScriptedModel(
        [[function_call("remove_plan_slide", {"slide_id": "p9"}, call_id="c1")], "done"]
    )

    await run(repos, model)

    assert "slide p9 does not exist" in (await tool_outputs(repos))[0]


async def test_interview_instructions_hold_the_current_plan(repos: Repos) -> None:
    await InterviewService.from_context(make_context(repos)).set_metas(["audience"], ["board"])
    model = ScriptedModel(["ok"])

    await run(repos, model)

    instructions = str(model.calls[0][-1].instructions)
    assert "audience=board" in instructions
    assert "Current plan:" in instructions


async def test_the_deck_agent_adds_a_slide_to_the_plan(repos: Repos, approved_plan: Plan) -> None:
    await repos.plan.save(approved_plan)
    slide = {"purpose": "close", "title": "Thanks", "content": {}}
    model = ScriptedModel(
        [[function_call("add_plan_slides", {"slides": [slide]}, call_id="c1")], "done"]
    )

    await run(repos, model)

    plan = await repos.plan.get()
    assert [s.title for s in plan.slides] == ["Slide 1", "Slide 2", "Thanks"]
    assert plan.slides[-1].added
