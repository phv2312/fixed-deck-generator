import asyncio
from collections.abc import Callable
from contextlib import nullcontext

from decks.agents.deck.services.writer import SlideWriter
from decks.jobs.attempt import RunLimits, SlideAttempt
from decks.jobs.merge import DeckMerge
from decks.jobs.models import ORCHESTRATOR, HoldCode, Run, SlideTask
from decks.jobs.outcomes import TaskOutcomes
from decks.jobs.repos import JobStores
from decks.repos import Repos

STALLED_QUESTION = "Trợ lý viết slide {slide_id} liên tục không phản hồi. Bạn muốn làm gì?"


class RunWorker:
    """Writes the slides of one run, each ready one in its own task, then saves the deck.

    What it cannot write it holds, and it reports that to the orchestrator.
    """

    def __init__(
        self,
        run: Run,
        repos: Repos,
        writer: SlideWriter,
        *,
        stores: JobStores,
        project_lock: asyncio.Lock,
        command_lock: asyncio.Lock,
        limits: RunLimits,
        clock: Callable[[], float],
        wake: Callable[[str], None],
    ) -> None:
        self.run = run
        self._repos = repos
        self._stores = stores
        self._project_lock = project_lock
        self._command_lock = command_lock
        self._wake = wake
        self._outcomes = TaskOutcomes(run, stores)
        self._attempt = SlideAttempt(
            run,
            repos,
            writer,
            stores=stores,
            outcomes=self._outcomes,
            limits=limits,
            clock=clock,
        )
        self._merge = DeckMerge(run, repos, writer, stores)
        self._active: dict[str, asyncio.Task[None]] = {}
        self._tasks: set[asyncio.Task[None]] = set()  # also those that are stopping
        self._changed = asyncio.Event()
        # After a crash, write one slide at a time, so that only the slide at fault counts it.
        crashed = any(t.starts and not t.settled for t in run.slides)
        self._careful = asyncio.Lock() if crashed else None

    @property
    def beats(self) -> dict[str, float]:
        """When each writer that is at work was last heard of."""
        return self._attempt.beats

    def changed(self) -> None:
        """Look at the tasks again: a command changed them."""
        self._changed.set()

    def drop(self, slide_id: str) -> None:
        """Stop the writer of the slide. Change the task first: it can start again at once."""
        if task := self._active.pop(slide_id, None):
            task.cancel()
        self.beats.pop(slide_id, None)
        self.changed()

    async def execute(self) -> None:
        try:
            while True:
                await self._start_ready()
                if self._active:
                    await self._wait()
                elif await self._finish():
                    return
        finally:
            for task in self._tasks:
                task.cancel()
            if self._tasks:
                await asyncio.wait(self._tasks)

    async def stall(self, slide_id: str) -> None:
        """A writer went silent: try again, then report it, then ask the user."""
        plan = await self._repos.plan.get()
        task, draft = self.run.find(slide_id), plan.slide(slide_id)
        # The writer can be done meanwhile: then it is not silent any more.
        if task is None or draft is None or slide_id not in self.beats:
            return
        task.stalls += 1
        if task.stalls > 1:  # held before the writer stops, so that it does not start again
            code = HoldCode.STALLED if task.stalls == 2 else HoldCode.QUESTION
            self._outcomes.mark_held(task, draft, code, "the writer is silent")
        self.drop(slide_id)
        if task.hold is None:
            return
        if task.hold is HoldCode.QUESTION:
            await self._outcomes.ask(task, STALLED_QUESTION.format(slide_id=slide_id))
        else:
            await self._outcomes.report(task)
        await self._stores.runs.save(self.run)
        self._wake(self.run.project_id)

    async def _start_ready(self) -> None:
        plan = await self._repos.plan.get()
        for task in list(self.run.slides):
            if plan.slide(task.slide_id) is None and not task.merged:
                self.run.slides.remove(task)  # the slide was deleted
                self.drop(task.slide_id)
            elif task.slide_id not in self._active and self.run.turn(task) == "writer":
                writing = asyncio.create_task(self._write(task))
                self._active[task.slide_id] = writing
                self._tasks.add(writing)

    async def _wait(self) -> None:
        """Wait until a writer is done or a command changed the tasks."""
        self._changed.clear()
        changed = asyncio.create_task(self._changed.wait())
        try:
            await asyncio.wait([*self._active.values(), changed], return_when="FIRST_COMPLETED")
        finally:
            changed.cancel()
        for slide_id, writing in list(self._active.items()):
            if writing.done():
                del self._active[slide_id]
                writing.result()

    async def _write(self, task: SlideTask) -> None:
        draft = (await self._repos.plan.get()).slide(task.slide_id)
        if draft is None:
            return
        async with self._careful or nullcontext():
            try:
                await self._attempt.write(task, draft)
            finally:
                self.beats.pop(task.slide_id, None)
        await self._stores.runs.save(self.run)

    async def _finish(self) -> bool:
        """Commit the deck. Return False when a command gave more work meanwhile."""
        async with self._project_lock, self._command_lock:
            if any(self.run.turn(t) == "writer" for t in self.run.slides):
                return False
            await self._merge.commit()
            self.run.status = "done"
            # Before the save: who sees the run done also sees that the orchestrator answers it.
            if await self._stores.inbox.pending(self.run.project_id, ORCHESTRATOR):
                self._wake(self.run.project_id)
            await self._stores.runs.save(self.run)
            return True
