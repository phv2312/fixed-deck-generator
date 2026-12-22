"""Play a recorded session again. Only the model is the tape: the rest is the code of the app.

A session is a folder with ``plan.json`` (the approved plan), ``tape.jsonl`` (see
``decks/agents/tape.py``) and ``baseline.json``. Each message of the user is sent when the work
before it is done. The slides are not measured: Chrome is not a part of this eval.
"""

import asyncio
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import cast

from agents import Agent, RunConfig
from agents.testing import ScriptedModel
from pydantic import BaseModel

from decks import limits
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.writer import SlideWriter
from decks.agents.engine.openai_engine import OpenAIEngine
from decks.agents.runner import ProjectRunner
from decks.agents.tape import Role, TapeEntry
from decks.jobs.attempt import RunLimits
from decks.jobs.models import Question
from decks.jobs.orchestrator import Orchestrator
from decks.jobs.repos import JobStores, QuestionRepository
from decks.jobs.services import DeckJobs
from decks.models.plan import Plan
from decks.repos import Repos
from tests.agents.conftest import make_context, make_runner
from tests.agents.deck.conftest import autospec_checker
from tests.conftest import make_repositories


class EvalMetrics(BaseModel):
    wasted_actions: int  # tool calls that failed, or repeated a call that worked
    repeated_questions: int  # questions that were asked before
    wakes: int  # turns that the deck agent took without a message of the user

    def worse_than(self, baseline: "EvalMetrics") -> list[str]:
        before = baseline.model_dump()
        return [
            f"{name}: {before[name]} -> {value}"
            for name, value in self.model_dump().items()
            if value > before[name]
        ]


class CountingJobs(DeckJobs):
    """The jobs of the app, which also note each tool call of the deck agent."""

    calls: list[tuple[str, str, bool]]

    async def tool_called(
        self, project_id: str, name: str, arguments: str, *, failed: bool
    ) -> None:
        self.calls.append((name, json.dumps(json.loads(arguments), sort_keys=True), failed))
        await super().tool_called(project_id, name, arguments, failed=failed)


class CountingQuestions(QuestionRepository):
    asked: list[tuple[str, str | None]]

    async def ask(self, project_id: str, question: Question) -> None:
        self.asked.append((question.text, question.slide_id))
        await super().ask(project_id, question)


class Replay:
    def __init__(self, session: Path, workspace: Path) -> None:
        self._session = session
        self._workspace = workspace
        self._tape = TapeEntry.load(session / "tape.jsonl")

    @property
    def baseline(self) -> EvalMetrics:
        text = (self._session / "baseline.json").read_text(encoding="utf-8")
        return EvalMetrics.model_validate_json(text)

    async def run(self) -> EvalMetrics:
        """The metrics of this replay. Fail when the code no longer fits the tape."""
        repositories = make_repositories(self._workspace)
        repos = await repositories.create("demo", "Demo")
        plan = (self._session / "plan.json").read_text(encoding="utf-8")
        await repos.plan.save(Plan.model_validate_json(plan))
        deck_model, writer_model = self._model("deck"), self._model("writer")
        stores = self._stores()
        writer = self._writer(writer_model)
        locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        run_config = RunConfig(model=deck_model, tracing_disabled=True)
        jobs = CountingJobs(
            stores,
            repositories,
            writer,
            locks,
            limits=RunLimits(retry_seconds=0, run_tokens=10**9, task_tokens=10**9),
            wake=lambda project_id: orchestrator.schedule(project_id),
        )
        jobs.calls = []
        runner = make_runner(run_config)
        orchestrator = Orchestrator(
            runner,
            jobs,
            stores.inbox,
            repositories,
            writer=writer,
            locks=locks,
        )
        try:
            for message in [e.user for e in self._tape if e.role == "deck" and e.user]:
                async with locks["demo"]:
                    await self._say(message, repos, jobs, runner)
                await self._settle(jobs, orchestrator)
        finally:
            await orchestrator.shutdown()
            await jobs.shutdown()
        left = (deck_model.remaining_steps, writer_model.remaining_steps)
        assert left == (0, 0), f"the code made fewer model calls than the tape has: {left} are left"
        return self._metrics(jobs, stores, deck_model)

    def _model(self, role: Role) -> ScriptedModel:
        return ScriptedModel([list(e.output) for e in self._tape if e.role == role])

    def _stores(self) -> JobStores:
        path = self._workspace / "runs.db"
        stores = JobStores.at(path)
        questions = CountingQuestions(path)
        questions.asked = []
        return JobStores(stores.runs, stores.inbox, questions)

    @staticmethod
    def _writer(model: ScriptedModel) -> SlideWriter:
        checker = autospec_checker()
        checker.check.return_value = []
        return SlideWriter(
            Agent[None](name="slide-writer", instructions="write"),
            DeckPrompts(),
            checker,
            None,
            OpenAIEngine(RunConfig(model=model, tracing_disabled=True)),
            max_attempts=limits.WRITER_ATTEMPTS.value,
            concurrency=1,  # the tape of the writers has one order
        )

    @staticmethod
    async def _say(message: str, repos: Repos, jobs: DeckJobs, runner: ProjectRunner) -> None:
        await jobs.user_spoke(repos.project_id)
        async for event in await runner.start(message, make_context(repos, jobs=jobs)):
            assert event.type != "error", f"the turn for {message!r} failed: {event}"

    @staticmethod
    async def _settle(jobs: DeckJobs, orchestrator: Orchestrator) -> None:
        async with asyncio.timeout(10):
            while True:
                run = await jobs.latest("demo")
                if (run is None or run.status != "running") and not orchestrator.busy("demo"):
                    return
                await asyncio.sleep(0.01)

    @staticmethod
    def _metrics(jobs: CountingJobs, stores: JobStores, deck: ScriptedModel) -> EvalMetrics:
        done = Counter((name, arguments) for name, arguments, failed in jobs.calls if not failed)
        failed = sum(failed for _, _, failed in jobs.calls)
        asked = Counter(cast(CountingQuestions, stores.questions).asked)
        # A turn without a message of the user opens with the state note of the deck.
        wakes = sum(
            cast(dict[str, object], call.input[-1]).get("role") == "developer"
            for call in deck.calls
        )
        return EvalMetrics(
            wasted_actions=failed + sum(n - 1 for n in done.values()),
            repeated_questions=sum(n - 1 for n in asked.values()),
            wakes=wakes,
        )
