from contextlib import AsyncExitStack
from functools import cached_property
from typing import Self

from agents import Agent, ModelSettings, OpenAIChatCompletionsModel, OpenAIResponsesModel, RunConfig
from agents.memory import SessionSettings
from openai import AsyncAzureOpenAI
from openai.types.shared import Reasoning

from decks.agents.catalog import SlideCatalog
from decks.agents.context import ProjectContext
from decks.agents.element.services import ElementAiEditor
from decks.agents.history import HistoryTrimmer
from decks.agents.runner import ProjectRunner
from decks.agents.upload.services import ImageDescriber
from decks.builders.templates import TemplateLibrary
from decks.repos import ProjectRepositories
from decks.settings import Settings
from decks.storages.local import LocalStorage


class Container:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._stack = AsyncExitStack()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.close()

    async def close(self) -> None:
        await self._stack.aclose()

    @cached_property
    def azure_client(self) -> AsyncAzureOpenAI:
        azure = self._settings.azure
        client = AsyncAzureOpenAI(
            azure_endpoint=azure.endpoint,
            api_key=azure.api_key.get_secret_value(),
            api_version=azure.api_version,
        )
        self._stack.push_async_callback(client.close)
        return client

    @cached_property
    def openai_model(self) -> OpenAIResponsesModel | OpenAIChatCompletionsModel:
        azure = self._settings.azure
        return (
            OpenAIResponsesModel(model=azure.deployment, openai_client=self.azure_client)
            if azure.api == "responses"
            else OpenAIChatCompletionsModel(model=azure.deployment, openai_client=self.azure_client)
        )

    @cached_property
    def run_config(self) -> RunConfig:
        azure = self._settings.azure
        model_settings = (
            ModelSettings(reasoning=Reasoning(effort=azure.reasoning_effort))
            if azure.reasoning_effort is not None
            else None
        )
        return RunConfig(
            model=self.openai_model,
            model_settings=model_settings,
            tracing_disabled=True,
            session_settings=SessionSettings(limit=self._settings.history_limit),
            call_model_input_filter=HistoryTrimmer(),
        )

    @cached_property
    def slide_catalog(self) -> SlideCatalog:
        return SlideCatalog()

    @cached_property
    def template_library(self) -> TemplateLibrary:
        return TemplateLibrary()

    @cached_property
    def interview_agent(self) -> Agent[ProjectContext]:
        from decks.agents.interview.factories import build_interview_agent

        return build_interview_agent(self.slide_catalog.prompt)

    @cached_property
    def deck_agent(self) -> Agent[ProjectContext]:
        from decks.agents.deck.factories import build_deck_agent

        return build_deck_agent()

    @cached_property
    def element_ai(self) -> ElementAiEditor:
        return ElementAiEditor(self.run_config)

    @cached_property
    def image_describer(self) -> ImageDescriber:
        from decks.agents.upload.factories import build_describe_agent

        return ImageDescriber(build_describe_agent(), self.run_config)

    @property
    def settings(self) -> Settings:
        return self._settings

    @cached_property
    def repositories(self) -> ProjectRepositories:
        root = self._settings.projects_root
        return ProjectRepositories(
            LocalStorage(root),
            lambda project_id: LocalStorage(root / project_id),
            token_budget=self._settings.token_budget,
        )

    @cached_property
    def runner(self) -> ProjectRunner:
        return ProjectRunner(
            self.interview_agent,
            self.deck_agent,
            run_config=self.run_config,
            max_turns=self._settings.max_turns,
        )
