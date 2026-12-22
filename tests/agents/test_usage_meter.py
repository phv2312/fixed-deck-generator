import pytest

from decks.agents.exceptions import ModelRunError
from decks.agents.usage import UsageMeter
from decks.models.usage import TokenUsage
from decks.repos import Repos
from decks.repos.exceptions import TokenBudgetExceededError
from tests.agents.conftest import make_context


def test_tokens_of_a_run_that_raised_are_added() -> None:
    meter = UsageMeter()
    used = TokenUsage(requests=1, input=100, output=20)
    meter.add_failed(ModelRunError(kind="MaxTurnsExceeded", detail="x", usage=used))
    assert (meter.total.requests, meter.total.total) == (1, 120)


def test_an_error_without_a_count_adds_nothing() -> None:
    meter = UsageMeter()
    meter.add_failed(TimeoutError())
    assert meter.total.requests == 0


async def test_ensure_budget_counts_the_main_run_that_is_still_running(repos: Repos) -> None:
    await repos.usage.set_budget(150)
    context = make_context(repos)
    context.run_usage = lambda: TokenUsage(requests=1, input=100)
    await context.ensure_budget()
    context.meter.add(TokenUsage(requests=1, input=50))
    with pytest.raises(TokenBudgetExceededError):
        await context.ensure_budget()
