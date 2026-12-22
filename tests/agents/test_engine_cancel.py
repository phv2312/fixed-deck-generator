import asyncio

from pydantic import BaseModel

from decks.agents.engine import AgentSpec, Tool, ToolInvocation
from decks.repos import Repos
from tests.agents.conftest import make_context
from tests.agents.scripted import ScriptedModel, function_call, scripted_engine


class NoArgs(BaseModel):
    pass


async def test_a_cancel_after_a_tool_saved_its_change_keeps_the_call(repos: Repos) -> None:
    saved = asyncio.Event()

    async def save(call: ToolInvocation[object], args: NoArgs) -> str:
        await repos.plan.commit(await repos.plan.get())
        saved.set()
        await asyncio.Event().wait()  # the tool has not returned when the cancel comes
        return "done"

    agent = AgentSpec[object]("test", "Save.", (Tool[object].of(NoArgs, save),))
    stream = scripted_engine(ScriptedModel([[function_call("save", {}, call_id="c1")]])).stream(
        agent,
        [{"role": "user", "content": "save"}],
        context=make_context(repos),
        session=repos.chat,
        max_turns=2,
    )

    async def read() -> None:
        async for _ in stream.steps():
            pass

    reader = asyncio.create_task(read())
    await saved.wait()
    await stream.cancel()
    await asyncio.wait([reader])

    items = await repos.chat.get_items()
    assert [(i.get("type"), i.get("call_id")) for i in items[1:]] == [
        ("function_call", "c1"),
        ("function_call_output", "c1"),
    ]
