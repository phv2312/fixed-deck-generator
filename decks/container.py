import asyncio
from collections import defaultdict
from contextlib import AsyncExitStack
from dataclasses import replace
from functools import cached_property
from typing import Self, assert_never

from agents import (
    Agent,
    Model,
    ModelSettings,
    OpenAIChatCompletionsModel,
    OpenAIResponsesModel,
    RunConfig,
    set_trace_processors,
)
from agents.memory import SessionSettings
from openai import AsyncAzureOpenAI
from openai.types.shared import Reasoning

from decks.agents.context import ProjectContext
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.checker import SlideChecker
from decks.agents.deck.services.decision import DecisionModel
from decks.agents.deck.services.reviewer import SlideReviewer
from decks.agents.deck.services.routing import Deployments
from decks.agents.deck.services.writer import SlideWriter
from decks.agents.element.services import ElementAiEditor
from decks.agents.engine import AgentEngine, Engine
from decks.agents.engine.claude_engine import ClaudeEngine, ClaudeModel
from decks.agents.engine.openai_engine import OpenAIEngine
from decks.agents.engine.pydantic_engine import PydanticEngine
from decks.agents.history import HistoryTrimmer
from decks.agents.runner import ProjectRunner
from decks.agents.tape import RecordingEngine, RecordingModel
from decks.agents.trace_log import TraceLog
from decks.agents.upload.services import ImageDescriber
from decks.jobs.attempt import RunLimits
from decks.jobs.orchestrator import Orchestrator
from decks.jobs.repos import JobStores
from decks.jobs.services import DeckJobs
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
    def openai_model(self) -> OpenAIResponsesModel | OpenAIChatCompletionsModel:
        return self._model(self.azure.deployment)

    def _model(self, deployment: str) -> OpenAIResponsesModel | OpenAIChatCompletionsModel:
        if self.azure.api == "responses":
            return OpenAIResponsesModel(model=deployment, openai_client=self.azure_client)
        return OpenAIChatCompletionsModel(model=deployment, openai_client=self.azure_client)

    @cached_property
    def run_config(self) -> RunConfig:
        azure = self.azure
        model_settings = (
            ModelSettings(reasoning=Reasoning(effort=azure.reasoning_effort))
            if azure.reasoning_effort is not None
            else None
        )
        # Before any run: it takes the place of the exporter of the SDK, which sends to OpenAI.
        set_trace_processors([TraceLog()])
        return RunConfig(
            model=self.openai_model,
            model_settings=model_settings,
            trace_include_sensitive_data=False,
            session_settings=SessionSettings(limit=self._settings.history_limit),
            call_model_input_filter=HistoryTrimmer(),
        )

    def _taped(self, run_config: RunConfig) -> RunConfig:
        """``run_config`` that records the answers of the deck agent, when a tape is asked for."""
        path = self._settings.tape_file
        if path is None:
            return run_config
        assert isinstance(run_config.model, Model)  # made by openai_model
        return replace(run_config, model=RecordingModel(run_config.model, "deck", path))

    @cached_property
    def engine(self) -> Engine:
        """The engine of the normal model, for the agents that give one answer."""
        return self._engine()

    @cached_property
    def deck_engine(self) -> AgentEngine:
        """The engine of the chat turns."""
        match self._settings.agent_backend:
            case AgentBackend.OPENAI:
                return OpenAIEngine(self._taped(self.run_config))
            case AgentBackend.CLAUDE:
                # Before any run: it takes the place of the exporter that sends to OpenAI.
                set_trace_processors([TraceLog()])
                return ClaudeEngine(
                    ClaudeModel(self.models.normal, self._settings.claude),
                    history_limit=self._settings.history_limit,
                )
            case _:
                assert_never(self._settings.agent_backend)

    @property
    def models(self) -> Deployments:
        """The models of the writers: the deployments of Azure, or the models of Claude."""
        match self._settings.agent_backend:
            case AgentBackend.OPENAI:
                azure = self.azure
                return Deployments(
                    normal=azure.deployment, easy=azure.easy_deployment, hard=azure.hard_deployment
                )
            case AgentBackend.CLAUDE:
                claude = self._settings.claude
                return Deployments(
                    normal=claude.model, easy=claude.easy_model, hard=claude.hard_model
                )
            case _:
                assert_never(self._settings.agent_backend)

    def _engine(self, model: str | None = None) -> Engine:
        """An engine of the chosen backend for ``model``, or for the normal model."""
        history_limit = self._settings.history_limit
        match self._settings.agent_backend:
            case AgentBackend.OPENAI:
                return PydanticEngine.azure(
                    self.azure_client,
                    self.azure,
                    model or self.azure.deployment,
                    history_limit=history_limit,
                )
            case AgentBackend.CLAUDE:
                return PydanticEngine.claude(
                    model or self.models.normal,
                    self._settings.claude,
                    history_limit=history_limit,
                )
            case _:
                assert_never(self._settings.agent_backend)

    def _writer_engine(self, model: str | None = None) -> Engine:
        """``_engine`` for a writer, which records its answers when a tape is asked for."""
        engine = self._engine(model)
        path = self._settings.tape_file
        return engine if path is None else RecordingEngine(engine, "writer", path)

    @cached_property
    def prompts(self) -> DeckPrompts:
        return DeckPrompts()

    @cached_property
    def chrome(self) -> Chrome:
        return Chrome()

    @cached_property
    def pages(self) -> DeckPages:
        return DeckPages()

    @cached_property
    def checker(self) -> SlideChecker:
        return SlideChecker(LayoutMeasurer(self.chrome, self.pages))

    @cached_property
    def reviewer(self) -> SlideReviewer:
        from decks.agents.deck.factories import build_slide_reviewer_agent

        renderer = SlideRenderer(self.chrome, self.pages)
        match self._settings.agent_backend:
            case AgentBackend.OPENAI:
                model = self.azure.reviewer_deployment
            case AgentBackend.CLAUDE:
                model = self._settings.claude.reviewer_model
            case _:
                assert_never(self._settings.agent_backend)
        engine = self.engine if model is None else self._engine(model)
        return SlideReviewer(build_slide_reviewer_agent(), renderer, self.prompts, engine)

    @cached_property
    def decisions(self) -> DecisionModel:
        from decks.agents.deck.factories import build_decision_agent

        easy = self.models.easy
        engine = self.engine if easy is None else self._engine(easy)
        return DecisionModel(build_decision_agent(), self.prompts, engine)

    @cached_property
    def slide_writer(self) -> SlideWriter:
        from decks.agents.deck.factories import build_slide_writer_agent

        settings, models = self._settings, self.models
        others = [m for m in (models.easy, models.hard) if m]
        # A replay reads the tape in order and has no reviewer, so record a session that way.
        taping = settings.tape_file is not None
        return SlideWriter(
            build_slide_writer_agent(),
            self.prompts,
            self.checker,
            self.reviewer if settings.reviewer_enabled and not taping else None,
            self._writer_engine(),
            max_attempts=settings.writer_max_attempts,
            concurrency=1 if taping else settings.writer_concurrency,
            deployments=models,
            engines={m: self._writer_engine(m) for m in others},
            decisions=self.decisions,
        )

    @cached_property
    def interview_agent(self) -> Agent[ProjectContext]:
        from decks.agents.interview.factories import build_interview_agent

        return build_interview_agent()

    @cached_property
    def deck_agent(self) -> Agent[ProjectContext]:
        from decks.agents.deck.factories import build_deck_agent

        return build_deck_agent()

    @cached_property
    def element_ai(self) -> ElementAiEditor:
        from decks.agents.element.factories import build_element_agent

        return ElementAiEditor(build_element_agent(), self.engine)

    @cached_property
    def image_describer(self) -> ImageDescriber:
        from decks.agents.upload.factories import build_describe_agent

        return ImageDescriber(build_describe_agent(), self.engine)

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
    def job_stores(self) -> JobStores:
        return JobStores.at(self._settings.projects_root / "runs.db")

    @cached_property
    def jobs(self) -> DeckJobs:
        settings = self._settings
        jobs = DeckJobs(
            self.job_stores,
            self.repositories,
            self.slide_writer,
            self.project_locks,
            limits=RunLimits(
                retry_seconds=settings.provider_retry_seconds,
                run_tokens=settings.run_token_budget,
                task_tokens=settings.task_token_budget,
            ),
            wake=lambda project_id: self.orchestrator.schedule(project_id),
        )
        self._stack.push_async_callback(jobs.shutdown)
        return jobs

    @cached_property
    def orchestrator(self) -> Orchestrator:
        orchestrator = Orchestrator(
            self.runner,
            self.jobs,
            self.job_stores.inbox,
            self.repositories,
            writer=self.slide_writer,
            locks=self.project_locks,
        )
        self._stack.push_async_callback(orchestrator.shutdown)
        return orchestrator

    @cached_property
    def runner(self) -> ProjectRunner:
        return ProjectRunner(
            self.interview_agent,
            self.deck_agent,
            engine=self.deck_engine,
            max_turns=self._settings.max_turns,
        )
