from pathlib import Path

import pytest

from decks.models.usage import TokenUsage
from decks.repos import ProjectRepositories, Repos
from decks.repos.exceptions import TokenBudgetExceededError
from decks.storages.local import LocalStorage


async def test_a_new_project_has_the_configured_budget_and_no_usage(tmp_path: Path) -> None:
    repositories = ProjectRepositories(
        LocalStorage(tmp_path),
        lambda project_id: LocalStorage(tmp_path / project_id),
        token_budget=7_000,
    )
    usage = await (await repositories.create("p", "P")).usage.get()
    assert usage.budget == 7_000
    assert usage.used.total == 0


async def test_add_accumulates_and_persists(repos: Repos) -> None:
    await repos.usage.add(TokenUsage(input=100, cached_input=60, output=10, requests=1))
    await repos.usage.add(TokenUsage(input=50, output=5, requests=1))
    stored = await repos.usage.get()
    assert stored.used == TokenUsage(input=150, cached_input=60, output=15, requests=2)


async def test_set_budget_keeps_the_usage(repos: Repos) -> None:
    await repos.usage.add(TokenUsage(input=100, requests=1))
    updated = await repos.usage.set_budget(500)
    assert updated.budget == 500
    assert updated.used.input == 100


async def test_ensure_available_raises_at_the_budget(repos: Repos) -> None:
    await repos.usage.set_budget(100)
    await repos.usage.ensure_available()
    await repos.usage.add(TokenUsage(input=100, requests=1))
    with pytest.raises(TokenBudgetExceededError) as error:
        await repos.usage.ensure_available()
    assert error.value.used == 100
    assert error.value.budget == 100


async def test_ensure_available_counts_pending_tokens(repos: Repos) -> None:
    await repos.usage.set_budget(100)
    with pytest.raises(TokenBudgetExceededError):
        await repos.usage.ensure_available(TokenUsage(output=100))
