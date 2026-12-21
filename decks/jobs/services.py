import asyncio
from collections import defaultdict
from collections.abc import Mapping
from contextlib import nullcontext, suppress
from uuid import uuid4

import structlog
from openai import APIConnectionError, InternalServerError, RateLimitError

from decks.agents.deck.models import MadeSlide, SlideBrief, WrittenSlide
from decks.agents.deck.services.generator import DeckGenerator
from decks.agents.deck.services.writer import SlideWriter
from decks.agents.events import EventSink
from decks.exceptions import AppError
from decks.jobs.models import HoldCode, Run, SlideTask
from decks.jobs.repos import RunRepository
from decks.models.plan import PlannedSlide
from decks.models.slides import Deck
from decks.repos import ProjectRepositories, Repos
from decks.repos.exceptions import TokenBudgetExceededError

logger = structlog.get_logger()

MAX_STARTS = 3  # a slide that was writing when the process died is tried this many times
FIRST_RETRY_SECONDS = 2.0
MAX_RETRY_SECONDS = 60.0
TRANSIENT_ERRORS = (APIConnectionError, InternalServerError, RateLimitError)


class RunGenerator(DeckGenerator):
    """The deck generator of a run: it keeps each slide and holds what it cannot write."""

    def __init__(
        self,
        run: Run,
        repos: Repos,
        writer: SlideWriter,
        *,
        runs: RunRepository,
        lock: asyncio.Lock,
        retry_seconds: float,
    ) -> None:
        super().__init__(
            repos.project,
            repos.plan,
            repos.deck,
            repos.assets,
            EventSink(),
            writer,
            budget_check=self._ensure_budget,
        )
        self._record = run
        self._runs = runs
        self._usage = repos.usage
        self._lock = lock
        self._retry_seconds = retry_seconds
        # After a crash, write one slide at a time, so that only the slide at fault counts it.
        crashed = any(t.starts and t.made is None for t in run.slides)
        self._careful = asyncio.Lock() if crashed else None

    async def make_slide(self, draft: PlannedSlide, brief: SlideBrief, total: int) -> MadeSlide:
        task = self._record.task(draft.id)
        if task.made is not None:
            return task.made
        async with self._careful or nullcontext():
            if task.starts >= MAX_STARTS:
                return await self._hold(task, draft, HoldCode.CRASHED, "the process stopped")
            task.starts += 1
            try:
                await self._runs.save(self._record)
                task.made = await self._make_with_retries(draft, brief, total)
            except asyncio.CancelledError:
                task.starts -= 1  # a clean stop is not a crash
                await self._runs.save(self._record)
                raise
            except TokenBudgetExceededError as error:
                return await self._hold(task, draft, HoldCode.BUDGET, str(error))
            except TRANSIENT_ERRORS as error:
                return await self._hold(task, draft, HoldCode.PROVIDER, type(error).__name__)
            except Exception as error:
                logger.exception("slide_failed", run_id=self._record.id, slide_id=draft.id)
                return await self._hold(task, draft, HoldCode.ERROR, type(error).__name__)
            if task.made.stood_in:  # the writer gave no slide
                task.hold = HoldCode.ERROR
            await self._runs.save(self._record)
            return task.made

    async def write(self, brief: SlideBrief) -> WrittenSlide:
        """Store the tokens after each slide, so that a stopped run does not lose them."""
        try:
            return await super().write(brief)
        finally:
            # Shielded: the meter is empty now, so a cancel must not stop the write.
            await asyncio.shield(self._usage.record(self._meter.take()))

    async def _ensure_budget(self) -> None:
        # The meter has the tokens of every slide in flight that are not stored yet.
        await self._usage.ensure_available(self._meter.total)

    async def save_deck(self, deck: Deck) -> int:
        """Commit the deck, but keep what was changed while the run wrote."""
        async with self._lock:
            current = await self._deck.find()
            if current is not None:
                order = [s.id for s in (await self._plan.get()).slides]
                base = self._record.base
                self._record.kept = deck.edited_in(current, base)
                deck = deck.keeping(current, self._record.kept, order)
            return await super().save_deck(deck)

    async def _make_with_retries(
        self, draft: PlannedSlide, brief: SlideBrief, total: int
    ) -> MadeSlide:
        """Wait and try again while the model service fails, for at most ``retry_seconds``."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self._retry_seconds
        delay = FIRST_RETRY_SECONDS
        while True:
            try:
                return await super().make_slide(draft, brief, total)
            except TRANSIENT_ERRORS:
                if loop.time() + delay > deadline:
                    raise
                await asyncio.sleep(delay)
                delay = min(delay * 2, MAX_RETRY_SECONDS)

    async def _hold(
        self, task: SlideTask, draft: PlannedSlide, code: HoldCode, reason: str
    ) -> MadeSlide:
        task.hold = code
        task.made = self.stand_in(draft, reason)
        await self._runs.save(self._record)
        return task.made


class DeckJobs:
    """Generate decks in the background, one run for each project at a time.

    A run outlives the request that started it, and ``resume`` goes on with it after a restart.
    """

    def __init__(
        self,
        runs: RunRepository,
        repositories: ProjectRepositories,
        writer: SlideWriter,
        locks: Mapping[str, asyncio.Lock],
        *,
        retry_seconds: float,
    ) -> None:
        self._runs = runs
        self._repositories = repositories
        self._writer = writer
        self._locks = locks
        self._retry_seconds = retry_seconds
        self._tasks: dict[str, asyncio.Task[None]] = {}  # by project
        # Start, retry and cancel of one project do not overlap. A chat turn already holds the
        # project lock, so this is another lock.
        self._starting: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def latest(self, project_id: str) -> Run | None:
        await self._repositories.for_project(project_id)
        return await self._runs.latest(project_id)

    async def start(self, project_id: str) -> str:
        """Start a run and return its id. A project that has a running run gets that one."""
        repos = await self._repositories.for_project(project_id)
        async with self._starting[project_id]:
            run = await self._runs.latest(project_id)
            if run is not None and run.status == "running":
                return run.id
            plan = await repos.plan.get()
            DeckGenerator.require_ready(plan)
            run = Run(
                id=uuid4().hex,
                project_id=project_id,
                base=await repos.deck.find(),
                slides=[SlideTask(slide_id=s.id) for s in plan.slides],
            )
            await self._launch(run, repos)
            return run.id

    async def retry(self, project_id: str) -> Run | None:
        """Write the held slides of the latest run again."""
        repos = await self._repositories.for_project(project_id)
        async with self._starting[project_id]:
            run = await self._runs.latest(project_id)
            deck = await repos.deck.find()
            if run is not None and run.status == "done" and run.held and deck is not None:
                run.retry(deck)
                await self._launch(run, repos)
            return run

    async def cancel(self, project_id: str) -> Run | None:
        """Stop the running run. The slides that it wrote stay in the run."""
        repos = await self._repositories.for_project(project_id)
        async with self._starting[project_id]:
            await self._stop(project_id)
            run = await self._runs.latest(project_id)
            if run is not None and run.status == "running":
                run.status = "cancelled"
                await self._runs.save(run)
                await repos.project.set_phase(await repos.deck.resting_phase())
            return run

    async def resume(self) -> None:
        for run in await self._runs.running():
            self._spawn(run)

    async def close(self) -> None:
        for project_id in list(self._tasks):
            await self._stop(project_id)

    async def _launch(self, run: Run, repos: Repos) -> None:
        await self._runs.save(run)
        await repos.project.set_phase("generating")  # the client sees it as soon as we return
        self._spawn(run)

    def _spawn(self, run: Run) -> None:
        task = asyncio.create_task(self._execute(run))
        self._tasks[run.project_id] = task
        task.add_done_callback(lambda done: self._forget(run.project_id, done))

    def _forget(self, project_id: str, task: asyncio.Task[None]) -> None:
        if self._tasks.get(project_id) is task:
            del self._tasks[project_id]

    async def _stop(self, project_id: str) -> None:
        task = self._tasks.get(project_id)
        if task is not None:
            task.cancel()
            await asyncio.wait([task])

    async def _execute(self, run: Run) -> None:
        try:
            repos = await self._repositories.for_project(run.project_id)
            generator = RunGenerator(
                run,
                repos,
                self._writer,
                runs=self._runs,
                lock=self._locks[run.project_id],
                retry_seconds=self._retry_seconds,
            )
            await generator.generate(await repos.plan.get())
            run.status = "done"
        except Exception:
            logger.exception("run_failed", run_id=run.id)
            run.status = "failed"
            with suppress(AppError):  # the project can be gone or unreadable
                repos = await self._repositories.for_project(run.project_id)
                await repos.project.set_phase(await repos.deck.resting_phase())
        await self._runs.save(run)
