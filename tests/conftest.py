from pathlib import Path

import pytest

from decks.models.build import Phase
from decks.repos import ProjectRepositories, Repos
from decks.storages.local import LocalStorage


def make_repositories(root: Path) -> ProjectRepositories:
    return ProjectRepositories(
        LocalStorage(root), lambda project_id: LocalStorage(root / project_id)
    )


async def phase_of(repos: Repos) -> Phase:
    return (await repos.plan.get()).phase(await repos.project.phase())


@pytest.fixture
async def repos(tmp_path: Path) -> Repos:
    return await make_repositories(tmp_path).create("demo", "Demo")
