import asyncio
import time
from collections import defaultdict
from collections.abc import Callable, Mapping
from contextlib import suppress

import structlog

from decks import limits
from decks.agents.deck.services.writer import SlideWriter
from decks.exceptions import AppError
from decks.jobs.attempt import RunLimits
from decks.jobs.models import Run
from decks.jobs.repos import JobStores
from decks.jobs.worker import RunWorker
from decks.repos import Repos

logger = structlog.get_logger()


class WorkerPool:
    """The writers that work now, for at most one run of each project, and their ticker."""

    def __init__(
        self,
        stores: JobStores,
        writer: SlideWriter,
        locks: Mapping[str, asyncio.Lock],
        *,
        limits: RunLimits,
        clock: Callable[[], float] = time.monotonic,
        wake: Callable[[str], None],
    ) -> None:
        self._stores = stores
        self._writer = writer
        self._locks = locks
        self._limits = limits
        self._clock = clock
        self._wake = wake
        self._workers: dict[str, tuple[RunWorker, asyncio.Task[None]]] = {}  # by project
        self._ticker: asyncio.Task[None] | None = None
        # Commands of one project do not overlap. A chat turn already holds the project lock,
        # so this is another lock.
        self._commands: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    def lock(self, project_id: str) -> asyncio.Lock:
        """Held while a command changes the run of the project."""
        return self._commands[project_id]

    def worker(self, project_id: str) -> RunWorker | None:
        entry = self._workers.get(project_id)
        return entry[0] if entry else None

    async def current(self, project_id: str) -> Run | None:
        """The latest run, as the object that its writers change while it runs."""
        worker = self.worker(project_id)
        if worker is not None and worker.run.status == "running":
            return worker.run
        return await self._stores.runs.latest(project_id)

    async def launch(self, run: Run, repos: Repos) -> None:
        """Save the run, and give it to its writers or tell them that it changed."""
        await self._stores.runs.save(run)
        if run.full:
            await repos.project.set_phase("generating")  # the client sees it as soon as we return
        worker = self.worker(run.project_id)
        if worker is not None and worker.run is run:
            worker.changed()
        else:  # a new run; a worker of an earlier one is on its way out
            self.start(run, repos)

    def start(self, run: Run, repos: Repos) -> None:
        worker = RunWorker(
            run,
            repos,
            self._writer,
            stores=self._stores,
            project_lock=self._locks[run.project_id],
            command_lock=self.lock(run.project_id),
            limits=self._limits,
            clock=self._clock,
            wake=self._wake,
        )
        task = asyncio.create_task(self._execute(worker, repos))
        self._workers[run.project_id] = (worker, task)

    async def stop(self, project_id: str) -> None:
        entry = self._workers.pop(project_id, None)
        if entry is not None:
            entry[1].cancel()
            await asyncio.wait([entry[1]])

    async def tick(self) -> None:
        """Act on each writer that was silent for too long."""
        for project_id, (worker, _) in list(self._workers.items()):
            async with self.lock(project_id):
                for slide_id, beat in list(worker.beats.items()):
                    if self._clock() - beat > limits.SILENCE_SECONDS.value:
                        await worker.stall(slide_id)

    def start_ticking(self) -> None:
        self._ticker = asyncio.create_task(self._tick_forever())

    async def shutdown(self) -> None:
        if self._ticker is not None:
            self._ticker.cancel()
        for project_id in list(self._workers):
            await self.stop(project_id)

    async def _tick_forever(self) -> None:
        while True:
            await asyncio.sleep(limits.TICK_SECONDS.value)
            try:
                await self.tick()
            except Exception:
                logger.exception("tick_failed")

    async def _execute(self, worker: RunWorker, repos: Repos) -> None:
        try:
            await worker.execute()
        except Exception:
            run = worker.run
            logger.exception("run_failed", run_id=run.id)
            run.status = "failed"
            with suppress(AppError):  # the project can be gone or unreadable
                await repos.project.set_phase(await repos.deck.resting_phase())
            await self._stores.runs.save(run)
        finally:
            entry = self._workers.get(repos.project_id)
            if entry is not None and entry[0] is worker:
                del self._workers[repos.project_id]
