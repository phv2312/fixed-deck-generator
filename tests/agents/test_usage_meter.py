import pytest
from agents import Agent, RunConfig, Runner, function_tool
from agents.exceptions import MaxTurnsExceeded
from agents.testing import ScriptedModel, function_call
from agents.usage import Usage

from decks.agents.usage import UsageMeter, usage_of
from decks.repos import Repos
from decks.repos.exceptions import TokenBudgetExceededError
from tests.agents.conftest import make_context

PER_CALL = Usage(requests=1, input_tokens=100, output_tokens=20, total_tokens=120)


@function_tool
def ping() -> str:
    """Do nothing."""
    return "pong"


async def test_tokens_of_a_run_that_raised_are_added() -> None:
    model = ScriptedModel(
        [[function_call("ping", {}, call_id="c1")], [function_call("ping", {}, call_id="c2")]],
        default_usage=PER_CALL,
    )
    agent = Agent(name="loop", tools=[ping])
    meter = UsageMeter()
    with pytest.raises(MaxTurnsExceeded) as error:
        await Runner.run(agent, "go", max_turns=1, run_config=RunConfig(model=model))
    meter.add_failed(error.value)
    assert (meter.total.requests, meter.total.total) == (1, 120)


def test_an_error_without_a_count_adds_nothing() -> None:
    meter = UsageMeter()
    meter.add_failed(TimeoutError())
    assert meter.total.requests == 0


def test_cached_tokens_are_read_from_the_details() -> None:
    usage = Usage(requests=1, input_tokens=100, output_tokens=5)
    usage.input_tokens_details.cached_tokens = 60
    assert usage_of(usage).cached_input == 60


async def test_ensure_budget_counts_the_main_run_that_is_still_running(repos: Repos) -> None:
    await repos.usage.set_budget(150)
    context = make_context(repos)
    context.run_usage = Usage(requests=1, input_tokens=100)
    await context.ensure_budget()
    context.meter.add(Usage(requests=1, input_tokens=50))
    with pytest.raises(TokenBudgetExceededError):
        await context.ensure_budget()
