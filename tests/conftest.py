from pathlib import Path

import pytest

from decks.repos import ProjectRepositories, Repos
from decks.storages.local import LocalStorage


def make_repositories(root: Path) -> ProjectRepositories:
    return ProjectRepositories(
        LocalStorage(root), lambda project_id: LocalStorage(root / project_id)
    )


@pytest.fixture
async def repos(tmp_path: Path) -> Repos:
    return await make_repositories(tmp_path).create("demo", "Demo")
