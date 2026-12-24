import asyncio
import tempfile
from collections import defaultdict
from contextlib import AsyncExitStack
from functools import cached_property
from pathlib import Path
from typing import Self, assert_never

from openai import AsyncAzureOpenAI
from pydantic_ai import Agent
from pydantic_ai.models import Model
from pydantic_ai.workspaces import LocalWorkspaceBackend, Workspace
from pydantic_ai_harness.sub_agents import DelegationTasks

from decks.agents.context import ProjectContext
from decks.agents.deck.factories import (
    build_deck_agent,
    build_slide_reviewer_agent,
    build_writer_agent,
)
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.checker import SlideChecker
from decks.agents.deck.services.reviewer import SlideReviewer
from decks.agents.deck.services.writing import SlideWriting
from decks.agents.element.factories import build_element_agent
from decks.agents.element.services import ElementAiEditor
from decks.agents.interview.factories import build_interview_agent
from decks.agents.llm import AgentModels
from decks.agents.models import Question
from decks.agents.runner import ProjectRunner
from decks.agents.upload.factories import build_describe_agent
from decks.agents.upload.services import ImageDescriber
from decks.repos import ProjectRepositories
from decks.settings import AgentBackend, AzureOpenAISettings, Settings
from decks.slides.chrome import Chrome
from decks.slides.measure import LayoutMeasurer
from decks.slides.pages import DeckPages
from decks.slides.render import SlideRenderer
from decks.storages.local import LocalStorage


class Container:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._stack = AsyncExitStack()

    async def __aenter__(self) -> Self:
        await self._stack.enter_async_context(self.tasks.opened())
        await self.recover()
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.close()

    async def close(self) -> None:
        await self._stack.aclose()

    @property
    def azure(self) -> AzureOpenAISettings:
        assert self._settings.azure is not None  # Settings reads it for the openai backend
        return self._settings.azure

    @cached_property
    def azure_client(self) -> AsyncAzureOpenAI:
        azure = self.azure
        client = AsyncAzureOpenAI(
            azure_endpoint=azure.endpoint,
            api_key=azure.api_key.get_secret_value(),
            api_version=azure.api_version,
        )
        self._stack.push_async_callback(client.close)
        return client

    @cached_property
    def model(self) -> Model:
        """The model of every agent but the reviewer."""
        return self._model(None)

    @cached_property
    def reviewer_model(self) -> Model:
        match self._settings.agent_backend:
            case AgentBackend.OPENAI:
                name = self.azure.reviewer_deployment
            case AgentBackend.CLAUDE:
                name = self._settings.claude.reviewer_model
            case _:
                assert_never(self._settings.agent_backend)
        return self.model if name is None else self._model(name)

    def _model(self, name: str | None) -> Model:
        """The model ``name`` of the chosen backend, or its normal model."""
        match self._settings.agent_backend:
            case AgentBackend.OPENAI:
                return AgentModels().azure(
                    self.azure_client, self.azure, name or self.azure.deployment
                )
            case AgentBackend.CLAUDE:
                claude = self._settings.claude
                return AgentModels().claude(name or claude.model, claude)
            case _:
                assert_never(self._settings.agent_backend)

    @cached_property
    def prompts(self) -> DeckPrompts:
        return DeckPrompts()

    @cached_property
    def chrome(self) -> Chrome:
        folder = tempfile.TemporaryDirectory(prefix="decks-chrome-")
        self._stack.callback(folder.cleanup)
        return Chrome(Workspace(LocalWorkspaceBackend(Path(folder.name))))

    @cached_property
    def pages(self) -> DeckPages:
        return DeckPages()

    @cached_property
    def checker(self) -> SlideChecker:
        return SlideChecker(LayoutMeasurer(self.chrome, self.pages))

    @cached_property
    def reviewer(self) -> SlideReviewer:
        return SlideReviewer(
            build_slide_reviewer_agent(self.reviewer_model),
            SlideRenderer(self.chrome, self.pages),
            self.prompts,
        )

    @cached_property
    def writer_agent(self) -> Agent[ProjectContext, str]:
        settings = self._settings
        reviewer = self.reviewer if settings.reviewer_enabled else None
        return build_writer_agent(
            self.model,
            SlideWriting(reviewer, self.prompts),
            attempts=settings.writer_max_attempts,
            concurrency=settings.writer_concurrency,
        )

    @cached_property
    def interview_agent(self) -> Agent[ProjectContext, str | Question]:
        return build_interview_agent(self.model)

    @cached_property
    def deck_agent(self) -> Agent[ProjectContext, str]:
        return build_deck_agent(self.model, self.writer_agent)

    @cached_property
    def element_ai(self) -> ElementAiEditor:
        return ElementAiEditor(build_element_agent(self.model))

    @cached_property
    def image_describer(self) -> ImageDescriber:
        return ImageDescriber(build_describe_agent(self.model))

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
    def project_locks(self) -> defaultdict[str, asyncio.Lock]:
        """One write lock for each project, in the memory of this process: run one worker."""
        return defaultdict(asyncio.Lock)

    @cached_property
    def tasks(self) -> DelegationTasks:
        """The writers that run or ran, in the memory of this process: run one worker."""
        return DelegationTasks()

    @cached_property
    def runner(self) -> ProjectRunner:
        return ProjectRunner(
            self.interview_agent,
            self.deck_agent,
            tasks=self.tasks,
            history_limit=self._settings.history_limit,
            max_turns=self._settings.max_turns,
        )

    async def recover(self) -> None:
        """Put back to rest the projects whose writers a stopped process took with it."""
        for project_id in await self.repositories.ids():
            repos = await self.repositories.for_project(project_id)
            if await repos.project.phase() == "generating":
                await repos.project.set_phase(await repos.deck.resting_phase())
