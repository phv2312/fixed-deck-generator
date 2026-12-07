from pathlib import Path

import pytest

from decks.models.plan import Plan
from decks.repos import ModelRepository, Repos
from decks.repos.exceptions import ArtifactCorruptError, ProjectNotFoundError
from decks.storages.local import LocalStorage
from tests.conftest import make_repositories


async def test_plan_round_trip(repos: Repos) -> None:
    """A saved plan loads back equal, and a new project has none."""
    assert await repos.plan.load() is None
    plan = Plan(meta={"audience": "board"})
    await repos.plan.save(plan)
    assert await repos.plan.load() == plan


async def test_state_defaults_to_draft(repos: Repos) -> None:
    """A new project starts in the draft phase."""
    assert (await repos.project.load_state()).phase == "draft"


async def test_unknown_project(tmp_path: Path) -> None:
    """Opening a project that does not exist raises a typed error."""
    with pytest.raises(ProjectNotFoundError) as info:
        await make_repositories(tmp_path).for_project("nope")
    assert str(info.value) == "project nope does not exist"


@pytest.mark.parametrize(("project_id",), [("",), ("..",), ("a/b",), (".hidden",), ("a\\b",)])
async def test_unsafe_project_id(tmp_path: Path, project_id: str) -> None:
    """An id that is not one plain segment never becomes a path."""
    with pytest.raises(ProjectNotFoundError):
        await make_repositories(tmp_path).for_project(project_id, must_exist=False)


async def test_corrupt_artifact(tmp_path: Path) -> None:
    """A file that does not match the model raises ArtifactCorruptError."""
    (tmp_path / "plan.json").write_text('{"revision": "x"}')
    with pytest.raises(ArtifactCorruptError):
        await ModelRepository(Plan, LocalStorage(tmp_path), "plan.json").load()


async def test_chat_session(repos: Repos) -> None:
    """The chat repository follows the SDK Session contract."""
    chat = repos.chat
    await chat.add_items([{"role": "user", "content": "a"}, {"role": "user", "content": "b"}])
    assert len(await chat.get_items()) == 2
    assert await chat.get_items(limit=1) == [{"role": "user", "content": "b"}]
    assert await chat.pop_item() == {"role": "user", "content": "b"}
    await chat.clear_session()
    assert await chat.get_items() == []
    assert await chat.pop_item() is None


async def test_ids_modified_at_and_delete(tmp_path: Path) -> None:
    """The repositories list the projects, report a change time, and delete a project."""
    repositories = make_repositories(tmp_path)
    await repositories.create("b", "B")
    await repositories.create("a", "A")
    (tmp_path / "not-a-project").mkdir()
    assert await repositories.ids() == ["a", "b"]
    assert (await repositories.modified_at("a")).tzinfo is not None
    await repositories.delete("a")
    assert await repositories.ids() == ["b"]
    with pytest.raises(ProjectNotFoundError):
        await repositories.delete("a")
