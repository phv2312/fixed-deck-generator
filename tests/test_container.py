from pathlib import Path

import pytest

from decks.container import Container
from decks.settings import Settings
from decks.slides.chrome import Chrome


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Settings:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://x.openai.azure.com/")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "secret")
    monkeypatch.setenv("AZURE_OPENAI_API_VERSION", "v1")
    monkeypatch.setenv("AZURE_OPENAI_DEPLOYMENT", "gpt")
    monkeypatch.delenv("AZURE_OPENAI_REASONING_EFFORT", raising=False)
    monkeypatch.setenv("DECKS_PROJECTS_ROOT", str(tmp_path / "projects"))
    return Settings()


async def test_reasoning_effort_reaches_the_model_only_when_set(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with Container(settings) as container:
        assert "openai_reasoning_effort" not in (container.model.settings or {})
    monkeypatch.setenv("AZURE_OPENAI_REASONING_EFFORT", "none")
    async with Container(Settings()) as container:
        assert container.model.settings == {"openai_reasoning_effort": "none"}


async def test_close_closes_the_azure_client(settings: Settings) -> None:
    async with Container(settings) as container:
        client = container.azure_client
        assert not client.is_closed()
    assert client.is_closed()


async def test_unused_client_is_not_created(settings: Settings) -> None:
    container = Container(settings)
    await container.close()
    assert "azure_client" not in vars(container)


async def test_dependencies_are_shared(settings: Settings) -> None:
    async with Container(settings) as container:
        assert container.runner is container.runner
        assert container.runner is not None


async def test_the_slide_services_are_shared(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(Chrome, "find", staticmethod(lambda: "/bin/chrome"))
    async with Container(settings) as container:
        assert container.writer_agent is container.writer_agent
        assert container.chrome is container.chrome
        assert container.element_ai is container.element_ai
        assert container.tasks is container.tasks


async def test_the_writer_settings_have_defaults_and_read_the_environment(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert (settings.writer_max_attempts, settings.writer_concurrency) == (3, 4)
    assert settings.reviewer_enabled
    monkeypatch.setenv("DECKS_WRITER_MAX_ATTEMPTS", "5")
    monkeypatch.setenv("DECKS_WRITER_CONCURRENCY", "2")
    monkeypatch.setenv("DECKS_REVIEWER_ENABLED", "false")
    changed = Settings()
    assert (changed.writer_max_attempts, changed.writer_concurrency) == (5, 2)
    assert not changed.reviewer_enabled


async def test_the_reviewer_uses_its_own_deployment_or_the_one_of_the_writer(  # FR-19
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with Container(settings) as container:
        assert container.reviewer_model is container.model
    monkeypatch.setenv("AZURE_OPENAI_REVIEWER_DEPLOYMENT", "judge")
    async with Container(Settings()) as container:
        assert (container.reviewer_model.model_name, container.model.model_name) == ("judge", "gpt")


@pytest.fixture
def claude(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """The default backend, on a machine with no Azure settings."""
    monkeypatch.delenv("DECKS_AGENT_BACKEND")
    for name in ("ENDPOINT", "API_KEY", "API_VERSION", "DEPLOYMENT"):
        monkeypatch.delenv(f"AZURE_OPENAI_{name}")
    monkeypatch.setattr(Chrome, "find", staticmethod(lambda: "/bin/chrome"))
    return monkeypatch


async def test_claude_is_the_default_and_needs_no_azure(claude: pytest.MonkeyPatch) -> None:
    async with Container(Settings()) as container:
        assert container.model.model_name == "sonnet"
        assert container.writer_agent is not None and container.runner is not None
    assert "azure_client" not in vars(container)


async def test_a_project_left_generating_goes_back_to_rest(settings: Settings) -> None:
    async with Container(settings) as container:
        repos = await container.repositories.create("p", "Demo")
        await repos.project.set_phase("generating")
    async with Container(settings) as container:
        repos = await container.repositories.for_project("p")
        assert await repos.project.phase() == "approved"


async def test_the_old_name_of_the_reviewer_switch_still_turns_it_off(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECKS_CRITIC_ENABLED", "false")
    assert not Settings().reviewer_enabled
    monkeypatch.delenv("DECKS_CRITIC_ENABLED")
    Path(".env").write_text("DECKS_CRITIC_ENABLED=false\n")
    assert not Settings().reviewer_enabled
