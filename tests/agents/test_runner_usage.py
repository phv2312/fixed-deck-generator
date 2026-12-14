from agents import RunConfig
from agents.testing import ScriptedModel, assistant_message, function_call
from agents.usage import Usage
from openai.types.responses.response_usage import InputTokensDetails, OutputTokensDetails

from decks.agents.models import StreamEvent, UsageUpdated
from decks.agents.runner import ProjectRunner
from decks.repos import Repos
from tests.agents.conftest import make_runner, stream_turn

PER_CALL = Usage(
    requests=1,
    input_tokens=100,
    input_tokens_details=InputTokensDetails(cached_tokens=40, cache_write_tokens=0),
    output_tokens=20,
    output_tokens_details=OutputTokensDetails(reasoning_tokens=0),
    total_tokens=120,
)


def _runner(model: ScriptedModel) -> ProjectRunner:
    return make_runner(RunConfig(model=model, tracing_disabled=True))


async def _collect(runner: ProjectRunner, repos: Repos) -> list[StreamEvent]:
    return [event async for event in await stream_turn(runner, repos, "hello")]


async def test_a_turn_stores_its_tokens_and_sends_the_usage_before_done(repos: Repos) -> None:
    model = ScriptedModel(
        [
            [function_call("set_meta", {"keys": ["audience"], "values": ["board"]}, call_id="c1")],
            [assistant_message("Noted.")],
        ],
        default_usage=PER_CALL,
    )
    events = await _collect(_runner(model), repos)
    assert [e.type for e in events][-2:] == ["usage", "done"]
    event = next(e for e in events if isinstance(e, UsageUpdated))
    assert (event.input, event.cached_input, event.output, event.total) == (200, 80, 40, 240)
    stored = await repos.usage.get()
    assert stored.used.total == 240
    assert stored.used.requests == 2
    assert event.budget == stored.budget
    assert event.remaining == stored.budget - 240


async def test_tokens_add_up_across_turns(repos: Repos) -> None:
    for _ in range(2):
        model = ScriptedModel([[assistant_message("Hi.")]], default_usage=PER_CALL)
        await _collect(_runner(model), repos)
    assert (await repos.usage.get()).used.total == 240


async def test_a_failed_turn_still_stores_the_tokens_it_used(repos: Repos) -> None:
    model = ScriptedModel(
        [[function_call("set_meta", {"keys": ["a"], "values": ["b"]}, call_id="c1")]],
        default_usage=PER_CALL,
    )
    runner = make_runner(RunConfig(model=model, tracing_disabled=True), max_turns=1)
    events = await _collect(runner, repos)
    types = [e.type for e in events]
    assert "error" in types
    assert types[-2:] == ["usage", "done"]
    assert (await repos.usage.get()).used.total == 120
