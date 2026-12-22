from enum import StrEnum
from pathlib import Path
from typing import Literal, Self

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from decks import limits


class AgentBackend(StrEnum):
    """What runs the agents."""

    OPENAI = "openai"  # the OpenAI Agents SDK with Azure OpenAI
    CLAUDE = "claude"  # the Claude Agent SDK with a Claude subscription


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
    # Writers of easy and of hard slides. None: those slides use `deployment` too.
    easy_deployment: str | None = None
    hard_deployment: str | None = None
    api: Literal["chat_completions", "responses"] = "responses"
    reasoning_effort: Literal["none", "minimal", "low", "medium", "high", "xhigh"] | None = None


class ClaudeSettings(BaseSettings):
    """Claude models. Read from ``DECKS_CLAUDE_*`` variables or from ``.env``."""

    model_config = SettingsConfigDict(
        env_prefix="DECKS_CLAUDE_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # The token of `claude setup-token`. None: the login of the Claude CLI on this machine.
    oauth_token: SecretStr | None = Field(default=None, validation_alias="CLAUDE_CODE_OAUTH_TOKEN")
    model: str = "sonnet"
    reviewer_model: str | None = None  # None: the reviewer uses `model` too
    # Writers of easy and of hard slides. None: those slides use `model` too.
    easy_model: str | None = None
    hard_model: str | None = None
    effort: Literal["low", "medium", "high", "xhigh", "max"] = "low"


class Settings(BaseSettings):
    """Application settings. Read from ``DECKS_*`` variables or from ``.env``."""

    model_config = SettingsConfigDict(
        env_prefix="DECKS_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    projects_root: Path = Path("projects")
    # Write each answer of the deck agent and of the writers to this file, for a replay eval.
    # The file holds the messages of the user and the slides.
    tape_file: Path | None = None
    max_turns: int = limits.TURN_MODEL_CALLS.value
    # Newest chat items that a turn loads from the session.
    history_limit: int = limits.HISTORY_ITEMS.value
    # Tokens of a new project
    token_budget: int = Field(default=limits.TOKEN_BUDGET.value, gt=0)
    upload_max_bytes: int = Field(default=limits.UPLOAD_BYTES.value, gt=0)
    # Pictures of one project
    upload_max_count: int = Field(default=limits.UPLOAD_COUNT.value, gt=0)
    # Tries of the writer for one slide
    writer_max_attempts: int = Field(default=limits.WRITER_ATTEMPTS.value, gt=0)
    # Slides that the writer makes at once
    writer_concurrency: int = Field(default=limits.WRITER_CONCURRENCY.value, gt=0)
    # Tokens of one run of the writers
    run_token_budget: int = Field(default=limits.RUN_TOKENS.value, gt=0)
    # Tokens of one slide in a run
    task_token_budget: int = Field(default=limits.TASK_TOKENS.value, gt=0)
    # Wait for a failing model service
    provider_retry_seconds: float = Field(default=limits.PROVIDER_RETRY_SECONDS.value, ge=0)
    # A model looks at each slide that is written. `DECKS_CRITIC_ENABLED` is the old name.
    reviewer_enabled: bool = Field(
        default=True,
        validation_alias=AliasChoices("DECKS_REVIEWER_ENABLED", "DECKS_CRITIC_ENABLED"),
    )
    agent_backend: AgentBackend = AgentBackend.CLAUDE
    claude: ClaudeSettings = Field(default_factory=ClaudeSettings)
    azure: AzureOpenAISettings | None = None  # read only for the openai backend
    title: str = "Slide Deck Generator"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    json_logs: bool = False

    @model_validator(mode="after")
    def _read_backend(self) -> Self:
        if self.agent_backend is AgentBackend.OPENAI:
            self.azure = self.azure or AzureOpenAISettings()
        elif self.tape_file is not None:
            message = "DECKS_TAPE_FILE records only with DECKS_AGENT_BACKEND=openai"
            raise ValueError(message)
        return self
