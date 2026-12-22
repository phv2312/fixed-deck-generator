import asyncio
from collections import defaultdict
from contextlib import AsyncExitStack
from dataclasses import replace
from functools import cached_property
from typing import Self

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
from decks.agents.history import HistoryTrimmer
from decks.agents.research.fetch import Fetcher
from decks.agents.research.services import ResearchService
from decks.agents.runner import ProjectRunner
from decks.agents.tape import RecordingModel, Role
from decks.agents.trace_log import TraceLog
from decks.agents.upload.services import ImageDescriber
from decks.jobs.attempt import RunLimits
from decks.jobs.orchestrator import Orchestrator
from decks.jobs.repos import JobStores, ProgramRepository
from decks.jobs.services import DeckJobs
from decks.programs.runner import sandbox_runner
from decks.programs.services import Programs
from decks.repos import ProjectRepositories
from decks.settings import Settings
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
        return self._model(self._settings.azure.deployment)

    def _model(self, deployment: str) -> OpenAIResponsesModel | OpenAIChatCompletionsModel:
        if self._settings.azure.api == "responses":
            return OpenAIResponsesModel(model=deployment, openai_client=self.azure_client)
        return OpenAIChatCompletionsModel(model=deployment, openai_client=self.azure_client)

    @cached_property
    def run_config(self) -> RunConfig:
        azure = self._settings.azure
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

    def _taped(self, run_config: RunConfig, role: Role) -> RunConfig:
        """``run_config`` that records its answers, when a tape is asked for."""
        path = self._settings.tape_file
        if path is None:
            return run_config
        assert isinstance(run_config.model, Model)  # made by _model
        return replace(run_config, model=RecordingModel(run_config.model, role, path))

    @cached_property
    def deck_run_config(self) -> RunConfig:
        return self._taped(self.run_config, "deck")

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
    def reviewer_run_config(self) -> RunConfig:
        deployment = self._settings.azure.reviewer_deployment
        if deployment is None:
            return self.run_config
        return replace(self.run_config, model=self._model(deployment))

    @cached_property
    def reviewer(self) -> SlideReviewer:
        from decks.agents.deck.factories import build_slide_reviewer_agent

        renderer = SlideRenderer(self.chrome, self.pages)
        return SlideReviewer(
            build_slide_reviewer_agent(), renderer, self.prompts, self.reviewer_run_config
        )

    @cached_property
    def decisions(self) -> DecisionModel:
        from decks.agents.deck.factories import build_decision_agent

        easy = self._settings.azure.easy_deployment
        run_config = (
            self.run_config if easy is None else replace(self.run_config, model=self._model(easy))
        )
        return DecisionModel(build_decision_agent(), self.prompts, run_config)

    @cached_property
    def slide_writer(self) -> SlideWriter:
        from decks.agents.deck.factories import build_slide_writer_agent

        settings, azure = self._settings, self._settings.azure
        others = [d for d in (azure.easy_deployment, azure.hard_deployment) if d]
        # A replay reads the tape in order and has no reviewer, so record a session that way.
        taping = settings.tape_file is not None
        return SlideWriter(
            build_slide_writer_agent(),
            self.prompts,
            self.checker,
            self.reviewer if settings.reviewer_enabled and not taping else None,
            self._taped(self.run_config, "writer"),
            max_attempts=settings.writer_max_attempts,
            concurrency=1 if taping else settings.writer_concurrency,
            deployments=Deployments(
                normal=azure.deployment, easy=azure.easy_deployment, hard=azure.hard_deployment
            ),
            run_configs={
                d: self._taped(replace(self.run_config, model=self._model(d)), "writer")
                for d in others
            },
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

        return ElementAiEditor(build_element_agent(), self.run_config)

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
            run_config=self.deck_run_config,
            locks=self.project_locks,
        )
        self._stack.push_async_callback(orchestrator.shutdown)
        return orchestrator

    @cached_property
    def research(self) -> ResearchService:
        from decks.agents.research.factories import (
            build_asker_agent,
            build_program_author_agent,
            build_researcher_agent,
        )

        return ResearchService(
            build_program_author_agent(),
            build_researcher_agent(),
            build_asker_agent(),
            fetcher=Fetcher(),
            run_config=self.run_config,
        )

    @cached_property
    def programs(self) -> Programs:
        programs = Programs(
            ProgramRepository(self._settings.projects_root / "runs.db"),
            self.repositories,
            self.job_stores.questions,
            self.research,
            runner=sandbox_runner(),
            token_bound=self._settings.run_token_budget,
            task_tokens=self._settings.task_token_budget,
        )
        self._stack.push_async_callback(programs.shutdown)
        return programs

    @cached_property
    def runner(self) -> ProjectRunner:
        return ProjectRunner(
            self.interview_agent,
            self.deck_agent,
            run_config=self.deck_run_config,
            max_turns=self._settings.max_turns,
        )
