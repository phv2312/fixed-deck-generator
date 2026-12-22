import json

import pytest
from openai.lib._pydantic import to_strict_json_schema

from decks.agents.context import ProjectContext
from decks.agents.deck.tools import DECK_TOOLS
from decks.agents.engine import AgentSpec, Tool
from decks.agents.interview.factories import build_interview_agent
from decks.agents.interview.services.interview import InterviewService
from decks.agents.interview.tools import INTERVIEW_TOOLS
from decks.repos import Repos
from tests.agents.conftest import make_context
from tests.agents.scripted import ScriptedModel, assistant_message, function_call, run_turn
from tests.conftest import phase_of


@pytest.mark.parametrize("tool", [*INTERVIEW_TOOLS, *DECK_TOOLS], ids=lambda t: t.name)
def test_tool_schema_is_strict_and_dict_free(tool: Tool[ProjectContext]) -> None:
    schema = json.dumps(to_strict_json_schema(tool.args))
    assert '"additionalProperties": true' not in schema


def _interviewer() -> AgentSpec[ProjectContext]:
    return build_interview_agent()


async def test_interviewer_records_a_fact_and_replies(repos: Repos) -> None:
    ctx = make_context(repos)
    script = ScriptedModel(
        [
            [function_call("set_meta", {"keys": ["audience"], "values": ["board"]}, call_id="c2")],
            [assistant_message("Noted. How many slides?")],
        ]
    )
    await run_turn(script, _interviewer(), "make a deck", ctx)
    assert script.remaining_steps == 0
    assert (await InterviewService.from_context(ctx).read()).meta == {"audience": "board"}
    assert await phase_of(ctx.repos) == "interviewing"
    assert len(await repos.chat.get_items()) > 0
    script.assert_complete()


async def test_question_ends_the_turn_and_emits_event(repos: Repos) -> None:
    ctx = make_context(repos)
    script = ScriptedModel(
        [
            [
                function_call(
                    "ask_user_question",
                    {
                        "question": "Who is the audience?",
                        "options": ["board", "team"],
                        "allow_multiple": False,
                        "free_text": True,
                    },
                    call_id="c2",
                )
            ],
        ]
    )
    outputs = await run_turn(script, _interviewer(), "hi", ctx)
    assert "Who is the audience?" in outputs[0]
    await ctx.sink.close()
    types = [e.type async for e in ctx.sink.events()]
    assert types == ["question", "done"]


async def test_tool_failure_names_the_cause(repos: Repos) -> None:
    ctx = make_context(repos)
    script = ScriptedModel(
        [
            [function_call("remove_plan_slide", {"slide_id": "p9"}, call_id="c1")],
            [assistant_message("done")],
        ]
    )
    outputs = await run_turn(script, _interviewer(), "remove it", ctx)
    assert outputs == ["slide p9 does not exist"]


async def test_interview_prompt_holds_the_current_plan(repos: Repos) -> None:
    ctx = make_context(repos)
    await InterviewService.from_context(ctx).set_metas(["audience"], ["board"])
    agent = _interviewer()
    assert callable(agent.instructions)
    text = await agent.instructions(ctx)
    assert "audience=board" in str(text)
    assert "Current plan:" in str(text)


async def test_tool_output_is_json(repos: Repos) -> None:
    ctx = make_context(repos)
    script = ScriptedModel(
        [
            [function_call("set_meta", {"keys": ["audience"], "values": ["board"]}, call_id="c1")],
            [assistant_message("done")],
        ]
    )
    outputs = await run_turn(script, _interviewer(), "for the board", ctx)
    assert isinstance(json.loads(outputs[0]), dict)
