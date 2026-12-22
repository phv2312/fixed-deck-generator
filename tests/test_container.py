from pathlib import Path

import pytest
from agents import OpenAIResponsesModel

from decks.agents.trace_log import TraceLog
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


async def test_reasoning_effort_default_is_unset(settings: Settings) -> None:
    async with Container(settings) as container:
        assert container.run_config.model_settings is None


async def test_reasoning_effort_reaches_run_config(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AZURE_OPENAI_REASONING_EFFORT", "none")
    async with Container(Settings()) as container:
        model_settings = container.run_config.model_settings
    assert model_settings is not None
    assert model_settings.reasoning is not None
    assert model_settings.reasoning.effort == "none"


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
        assert container.slide_writer is container.slide_writer
        assert container.chrome is container.chrome
        assert container.element_ai is container.element_ai
        assert container.slide_writer.checker is container.checker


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
        assert container.reviewer_run_config is container.run_config
    monkeypatch.setenv("AZURE_OPENAI_REVIEWER_DEPLOYMENT", "judge")
    async with Container(Settings()) as container:
        model = container.reviewer_run_config.model
        assert isinstance(model, OpenAIResponsesModel)
        assert (model.model, container.openai_model.model) == ("judge", "gpt")


async def test_the_old_name_of_the_reviewer_switch_still_turns_it_off(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECKS_CRITIC_ENABLED", "false")
    assert not Settings().reviewer_enabled
    monkeypatch.delenv("DECKS_CRITIC_ENABLED")
    Path(".env").write_text("DECKS_CRITIC_ENABLED=false\n")
    assert not Settings().reviewer_enabled


@pytest.mark.parametrize(("tape", "reviewed"), [(None, True), ("tape.jsonl", False)])
async def test_a_recorded_session_is_written_as_the_replay_reads_it(  # FR-29
    settings: Settings, monkeypatch: pytest.MonkeyPatch, tape: str | None, *, reviewed: bool
) -> None:
    if tape:
        monkeypatch.setenv("DECKS_TAPE_FILE", tape)

    async with Container(Settings()) as container:
        writer = container.slide_writer

    assert (writer._reviewer is not None) is reviewed


async def test_traces_are_logged_here_and_sent_nowhere(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    processors: list[object] = []
    monkeypatch.setattr("decks.container.set_trace_processors", processors.extend)

    async with Container(settings) as container:
        run_config = container.run_config

    assert [type(p) for p in processors] == [TraceLog]  # no exporter of the SDK is left
    assert not run_config.tracing_disabled
    assert not run_config.trace_include_sensitive_data
