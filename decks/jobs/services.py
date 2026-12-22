import asyncio
import time
from collections import defaultdict
from collections.abc import Callable, Mapping
from contextlib import suppress
from uuid import uuid4

import structlog

from decks.agents.deck.models import SpawnOrder
from decks.agents.deck.services.generator import DeckGenerator
from decks.agents.deck.services.writer import SlideWriter
from decks.agents.exceptions import NoRunningWriterError
from decks.exceptions import AppError
from decks.jobs.attempt import RunLimits
from decks.jobs.commands import CommandRunner
from decks.jobs.exceptions import QuestionNotFoundError
from decks.jobs.models import JOBS, ORCHESTRATOR, CallTally, Command, Question, Run
from decks.jobs.orders import OrderCheck
from decks.jobs.pool import WorkerPool
from decks.jobs.repos import JobStores
from decks.models.review import Verdict
from decks.repos import ProjectRepositories
from decks.repos.exceptions import SlideNotFoundError

logger = structlog.get_logger()


class DeckJobs:
    """Write slides in the background, one run for each project at a time.

    A run outlives the request that started it, and ``resume`` goes on with it after a restart.
    This is what the rest of the application calls. ``CommandRunner`` changes the runs, and
    ``WorkerPool`` writes them.
    """

    def __init__(
        self,
        stores: JobStores,
        repositories: ProjectRepositories,
        writer: SlideWriter,
        locks: Mapping[str, asyncio.Lock],
        *,
        limits: RunLimits,
        clock: Callable[[], float] = time.monotonic,
        wake: Callable[[str], None] = lambda _: None,
    ) -> None:
        self._stores = stores
        self._repositories = repositories
        self._wake = wake
        self._pool = WorkerPool(stores, writer, locks, limits=limits, clock=clock, wake=wake)
        self._commands = CommandRunner(stores, self._pool)
        # Since the user last said something. A restart forgets it, and counts again.
        self._calls: defaultdict[str, CallTally] = defaultdict(CallTally)

    async def latest(self, project_id: str) -> Run | None:
        await self._repositories.for_project(project_id)
        return await self._stores.runs.latest(project_id)

    async def spawn(self, project_id: str, order: SpawnOrder, *, key: str) -> str:
        """Start writers, in the running run or in a new one, and return the run id."""
        repos = await self._repositories.for_project(project_id)
        async with self._pool.lock(project_id):
            plan = await repos.plan.get()
            DeckGenerator.require_ready(plan)
            run = await self._pool.current(project_id)
            if run is not None and key in run.commands:
                return run.id
            order = await OrderCheck(repos, plan, run).checked(order)
            running = run is not None and run.status == "running"
            command = Command(
                kind="spawn",
                run_id=run.id if run is not None and running else uuid4().hex,
                order=order,
                drafts=plan.drafts_from(order.new_slides, added=True),
            )
            await self._commands.send(repos, command, key)
            latest = await self._pool.current(project_id)
            return latest.id if latest else command.run_id

    async def steer(
        self, project_id: str, text: str, slide_ids: list[str], *, restart: bool, key: str
    ) -> list[str]:
        """Pass the words of the user to writers of the running run, and return their slides."""
        repos = await self._repositories.for_project(project_id)
        async with self._pool.lock(project_id):
            run = await self._pool.current(project_id)
            if run is None or run.status != "running":
                raise NoRunningWriterError
            targets = slide_ids or [t.slide_id for t in run.slides if t.hold is None]
            for slide_id in targets:
                if run.find(slide_id) is None:
                    raise SlideNotFoundError(slide_id)
            command = Command(kind="steer", slide_ids=targets, text=text, restart=restart)
            await self._commands.send(repos, command, key)
            return targets

    async def close_tasks(self, project_id: str, slide_ids: list[str], *, key: str) -> None:
        """Accept held slides as they are. Without ``slide_ids``, stop the running run."""
        repos = await self._repositories.for_project(project_id)
        async with self._pool.lock(project_id):
            await self._commands.send(repos, Command(kind="close", slide_ids=slide_ids), key)

    async def cancel(self, project_id: str) -> Run | None:
        """Stop the running run. The slides that it wrote stay in the run."""
        repos = await self._repositories.for_project(project_id)
        async with self._pool.lock(project_id):
            await self._commands.send(repos, Command(kind="cancel"), uuid4().hex)
            return await self._stores.runs.latest(project_id)

    async def retry(self, project_id: str) -> Run | None:
        """Write the held slides of the latest run again."""
        repos = await self._repositories.for_project(project_id)
        async with self._pool.lock(project_id):
            run = await self._pool.current(project_id)
            deck = await repos.deck.find()
            if run is not None and run.status == "done" and run.held and deck is not None:
                run.retry(deck)
                await self._pool.launch(run, repos)
            return run

    async def ask(
        self, project_id: str, text: str, *, options: list[str], slide_id: str | None = None
    ) -> None:
        question = Question(text=text, options=options, slide_id=slide_id)
        await self._stores.questions.ask(project_id, question)

    async def ask_findings(self, project_id: str, slide_id: str, verdict: Verdict) -> None:
        """Ask the user what the reviewer cannot decide, for a review outside a run."""
        for question in Question.of_verdict(slide_id, verdict):
            await self._stores.questions.ask(project_id, question)

    async def words(self, project_id: str, slide_id: str) -> list[str]:
        """What the user said about the slide, also what no writer read yet."""
        run = await self._stores.runs.latest(project_id)
        task = run.find(slide_id) if run else None
        read = task.messages if task else []
        waiting = await self._stores.inbox.pending(project_id, f"writer:{slide_id}")
        return [*read, *(m.body for m in waiting if m.body not in read)]

    async def questions(self, project_id: str) -> list[Question]:
        await self._repositories.for_project(project_id)
        return await self._stores.questions.open(project_id)

    async def answer(self, project_id: str, question_id: str, answer: str) -> None:
        """Keep the answer, and give it to the orchestrator and to the writer of its slide."""
        await self._repositories.for_project(project_id)
        question = await self._stores.questions.find(project_id, question_id)
        if question is None:
            raise QuestionNotFoundError(question_id)
        if question.answer is not None:
            return
        if question.program_id is not None:  # only its program acts on it
            question.answer = answer
            await self._stores.questions.save(project_id, question)
            return
        said = f"Question: {question.text}\nAnswer of the user: {answer}"
        key, about = f"answer:{question.id}", question.slide_id
        if about is not None:
            await self._stores.inbox.post(project_id, f"writer:{about}", key=f"w{key}", body=said)
        body = f"{about or 'deck'} {said}"
        await self._stores.inbox.post(project_id, ORCHESTRATOR, key=key, body=body)
        question.answer = answer
        await self._stores.questions.save(project_id, question)
        await self.user_spoke(project_id)
        self._wake(project_id)

    async def user_spoke(self, project_id: str) -> None:
        """The user said something: the orchestrator may wake on its own again."""
        self._calls.pop(project_id, None)
        await self._stores.inbox.set_wakes(project_id, 0)

    async def tool_called(
        self, project_id: str, name: str, arguments: str, *, failed: bool
    ) -> None:
        """Report a call that the deck agent repeats in a loop, once."""
        if report := self._calls[project_id].note(name, arguments, failed=failed):
            await self._stores.inbox.post(
                project_id, ORCHESTRATOR, key=f"loop:{uuid4().hex}", body=report
            )
            self._wake(project_id)

    async def state(self, project_id: str) -> dict[str, str]:
        """One line for the deck and one for each plan slide, for the deck agent."""
        repos = await self._repositories.for_project(project_id)
        plan = await repos.plan.get()
        run = await self._stores.runs.latest(project_id)
        return Run.state_lines(run, plan, (await repos.memory.get()).directives)

    async def reports(self, project_id: str) -> dict[int, str]:
        pending = await self._stores.inbox.pending(project_id, ORCHESTRATOR)
        return {m.id: m.body for m in pending}

    async def answers(self, project_id: str) -> str:
        """The answers of the user that the deck agent has not handled yet."""
        pending = await self._stores.inbox.pending(project_id, ORCHESTRATOR)
        return "\n".join(m.body for m in pending if m.key.startswith("answer:"))

    async def ack(self, ids: list[int]) -> None:
        await self._stores.inbox.ack(ids)

    async def tick(self) -> None:
        """Act on each writer that was silent for too long."""
        await self._pool.tick()

    async def resume(self) -> None:
        for project_id in await self._stores.inbox.projects_with(JOBS):
            try:
                repos = await self._repositories.for_project(project_id)
                async with self._pool.lock(project_id):
                    await self._commands.deliver(repos)
            except Exception:  # one project must not stop the others
                logger.exception("command_failed", project_id=project_id)
        for run in await self._stores.runs.running():
            if self._pool.worker(run.project_id) is None:
                with suppress(AppError):
                    self._pool.start(run, await self._repositories.for_project(run.project_id))
        for project_id in await self._stores.inbox.projects_with(ORCHESTRATOR):
            self._wake(project_id)
        self._pool.start_ticking()

    async def shutdown(self) -> None:
        await self._pool.shutdown()
