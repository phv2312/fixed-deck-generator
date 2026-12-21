from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from decks.models.usage import DEFAULT_TOKEN_BUDGET


class AzureOpenAISettings(BaseSettings):
    """Azure OpenAI connection. Read from ``AZURE_OPENAI_*`` variables or from ``.env``."""

    model_config = SettingsConfigDict(
        env_prefix="AZURE_OPENAI_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    endpoint: str
    api_key: SecretStr
    api_version: str
    deployment: str
    reviewer_deployment: str | None = None  # None: the reviewer uses `deployment` too
    api: Literal["chat_completions", "responses"] = "responses"
    reasoning_effort: Literal["none", "minimal", "low", "medium", "high", "xhigh"] | None = None


class Settings(BaseSettings):
    """Application settings. Read from ``DECKS_*`` variables or from ``.env``."""

    model_config = SettingsConfigDict(
        env_prefix="DECKS_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    projects_root: Path = Path("projects")
    max_turns: int = 20
    history_limit: int = 20  # newest chat items that a turn loads from the session
    token_budget: int = Field(default=DEFAULT_TOKEN_BUDGET, gt=0)  # tokens of a new project
    upload_max_bytes: int = Field(default=10 * 1024 * 1024, gt=0)
    upload_max_count: int = Field(default=20, gt=0)  # pictures of one project
    writer_max_attempts: int = Field(default=3, gt=0)  # tries of the writer for one slide
    writer_concurrency: int = Field(default=4, gt=0)  # slides that the writer makes at once
    run_token_budget: int = Field(default=512_000, gt=0)  # tokens of one run of the writers
    task_token_budget: int = Field(default=150_000, gt=0)  # tokens of one slide in a run
    provider_retry_seconds: float = Field(default=1800, ge=0)  # wait for a failing model service
    # A model looks at each slide that is written. `DECKS_CRITIC_ENABLED` is the old name.
    reviewer_enabled: bool = Field(
        default=True,
        validation_alias=AliasChoices("DECKS_REVIEWER_ENABLED", "DECKS_CRITIC_ENABLED"),
    )
    azure: AzureOpenAISettings = Field(default_factory=AzureOpenAISettings)
    title: str = "Slide Deck Generator"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    json_logs: bool = False
