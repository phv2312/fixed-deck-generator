from pathlib import Path

import pytest

from decks.settings import Settings


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Settings:
    """Fake Azure settings: a smoke test never reaches a real model."""
    monkeypatch.setenv("DECKS_AGENT_BACKEND", "openai")
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://x.openai.azure.com/")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "secret")
    monkeypatch.setenv("AZURE_OPENAI_API_VERSION", "v1")
    monkeypatch.setenv("AZURE_OPENAI_DEPLOYMENT", "gpt")
    monkeypatch.setenv("DECKS_PROJECTS_ROOT", str(tmp_path / "projects"))
    monkeypatch.setenv("DECKS_REVIEWER_ENABLED", "false")
    return Settings(_env_file=None)
