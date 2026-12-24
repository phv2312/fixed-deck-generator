from pathlib import Path

import pytest
from pydantic_ai import Conversation
from pydantic_ai.messages import ModelRequest

from decks.models.plan import Plan
from decks.repos import ModelRepository, Repos
from decks.repos.exceptions import ArtifactCorruptError, ProjectNotFoundError
from decks.storages.local import LocalStorage
from tests.conftest import make_repositories


async def test_plan_round_trip(repos: Repos) -> None:
    plan = Plan(meta={"audience": "board"})
    await repos.plan.save(plan)
    assert await repos.plan.get() == plan


async def test_plan_get_is_empty_without_a_file(repos: Repos) -> None:
    assert await repos.plan.get() == Plan()


async def test_a_new_project_has_no_build_phase(repos: Repos) -> None:
    assert await repos.project.phase() == "draft"


async def test_the_build_phase_is_stored(repos: Repos) -> None:
    await repos.project.set_phase("generated")
    assert await repos.project.phase() == "generated"


async def test_unknown_project(tmp_path: Path) -> None:
    with pytest.raises(ProjectNotFoundError) as info:
        await make_repositories(tmp_path).for_project("nope")
    assert str(info.value) == "project nope does not exist"


@pytest.mark.parametrize(("project_id",), [("",), ("..",), ("a/b",), (".hidden",), ("a\\b",)])
async def test_unsafe_project_id(tmp_path: Path, project_id: str) -> None:
    with pytest.raises(ProjectNotFoundError):
        await make_repositories(tmp_path).for_project(project_id, must_exist=False)


async def test_corrupt_artifact(tmp_path: Path) -> None:
    (tmp_path / "plan.json").write_text('{"revision": "x"}')
    with pytest.raises(ArtifactCorruptError):
        await ModelRepository(Plan, LocalStorage(tmp_path), "plan.json").load()


async def test_the_conversation_keeps_its_messages(repos: Repos) -> None:
    store = repos.conversation
    conversation = Conversation(
        conversation_id="demo", messages=[ModelRequest.user_text_prompt("a")]
    )
    await store.save(conversation, scope="demo")

    loaded = await store.load("demo")

    assert loaded is not None
    assert loaded.messages == conversation.messages


async def test_ids_modified_at_and_delete(tmp_path: Path) -> None:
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
