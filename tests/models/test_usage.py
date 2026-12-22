import pytest
from pydantic import ValidationError

from decks.models.usage import ProjectUsage, TokenUsage


def test_total_is_input_plus_output_and_cached_is_not_added() -> None:
    usage = TokenUsage(input=100, cached_input=80, output=20, requests=1)
    assert usage.total == 40  # 80 of the input came from the cache


def test_plus_adds_every_field() -> None:
    first = TokenUsage(input=10, cached_input=4, output=2, requests=1)
    second = TokenUsage(input=5, cached_input=1, output=3, requests=2)
    assert first.plus(second) == TokenUsage(input=15, cached_input=5, output=5, requests=3)


def test_project_usage_reports_remaining_and_percent() -> None:
    usage = ProjectUsage(budget=1000).with_added(TokenUsage(input=200, output=50))
    assert usage.remaining == 750
    assert usage.percent == 25.0
    assert not usage.exceeded


def test_project_usage_is_exceeded_at_the_budget_and_stays_in_range() -> None:
    usage = ProjectUsage(budget=100).with_added(TokenUsage(input=150, output=50))
    assert usage.exceeded
    assert usage.remaining == 0
    assert usage.percent == 100.0


def test_with_budget_keeps_the_used_tokens() -> None:
    usage = ProjectUsage(budget=1000).with_added(TokenUsage(input=300))
    smaller = usage.with_budget(200)
    assert smaller.used == usage.used
    assert smaller.exceeded


def test_budget_must_be_positive() -> None:
    with pytest.raises(ValidationError):
        ProjectUsage(budget=0)
