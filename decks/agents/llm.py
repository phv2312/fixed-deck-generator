import os
import tempfile

import openai
from pydantic_ai.models import Model
from pydantic_ai.models.anthropic import AnthropicModelSettings
from pydantic_ai.models.claude_agent import ClaudeAgentModel
from pydantic_ai.models.openai import (
    OpenAIChatModel,
    OpenAIChatModelSettings,
    OpenAIResponsesModel,
)
from pydantic_ai.providers.claude_agent import ClaudeAgentProvider
from pydantic_ai.providers.openai import OpenAIProvider

from decks import limits
from decks.settings import AzureOpenAISettings, ClaudeSettings


class AgentModels:
    """Build the models of the agents. After this, no code knows the model service."""

    def __init__(self) -> None:
        # Else Pydantic AI prints a banner and asks a server for new versions.
        os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
        os.environ.setdefault("PYDANTIC_AI_NO_VERSION_CHECK", "1")

    def claude(self, name: str, settings: ClaudeSettings) -> Model:
        """The Claude model ``name`` on the subscription, through Claude Code.

        Claude Code reads its token only from the environment, so this sets it for the process.
        """
        if settings.oauth_token is not None:
            os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = settings.oauth_token.get_secret_value()
        return ClaudeAgentModel(
            name,
            provider=ClaudeAgentProvider(cwd=tempfile.gettempdir()),
            settings=AnthropicModelSettings(
                anthropic_effort=settings.effort, max_tokens=limits.CLAUDE_OUTPUT_TOKENS.value
            ),
        )

    def azure(
        self, client: openai.AsyncAzureOpenAI, settings: AzureOpenAISettings, deployment: str
    ) -> Model:
        kind = OpenAIResponsesModel if settings.api == "responses" else OpenAIChatModel
        model_settings = OpenAIChatModelSettings()
        if settings.reasoning_effort is not None:
            model_settings["openai_reasoning_effort"] = settings.reasoning_effort
        return kind(
            deployment, provider=OpenAIProvider(openai_client=client), settings=model_settings
        )
