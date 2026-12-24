from decks.agents.exceptions import ModelRunError
from decks.agents.usage import UsageMeter
from decks.models.usage import TokenUsage


def test_tokens_of_a_run_that_raised_are_added() -> None:
    meter = UsageMeter()
    used = TokenUsage(requests=1, input=100, output=20)
    meter.add_failed(ModelRunError(kind="MaxTurnsExceeded", detail="x", usage=used))
    assert (meter.total.requests, meter.total.total) == (1, 120)


def test_an_error_without_a_count_adds_nothing() -> None:
    meter = UsageMeter()
    meter.add_failed(TimeoutError())
    assert meter.total.requests == 0
