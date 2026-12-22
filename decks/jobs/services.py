import asyncio
import time
from collections import defaultdict
from collections.abc import Callable, Mapping
from contextlib import suppress
from uuid import uuid4

import structlog

from decks import limits
from decks.agents.deck.models import SpawnOrder
from decks.agents.deck.services.generator import DeckGenerator
from decks.agents.deck.services.writer import SlideWriter
from decks.agents.exceptions import (
    DeckBeingWrittenError,
    NoRunningWriterError,
    RunCancelledError,
    UnaskedRedrawError,
)
from decks.exceptions import AppError
from decks.jobs.exceptions import QuestionNotFoundError
from decks.jobs.models import JOBS, ORCHESTRATOR, CallTally, Command, Question, Run, SlideTask
from decks.jobs.repos import JobStores
from decks.jobs.worker import RunLimits, RunWorker
from decks.models.plan import Plan
from decks.models.review import Verdict
from decks.models.slides import Deck
from decks.repos import ProjectRepositories, Repos
from decks.repos.exceptions import DeckMissingError, SlideNotFoundError

logger = structlog.get_logger()


class DeckJobs:
    """Write slides in the background, one run for each project at a time.

    A run outlives the request that started it, and ``resume`` goes on with it after a restart.
    Each command is a message of the inbox first, and it is acked when it is done.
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
        # Since the user last said something. A restart forgets it, and counts again.
        self._calls: defaultdict[str, CallTally] = defaultdict(CallTally)

    async def latest(self, project_id: str) -> Run | None:
        await self._repositories.for_project(project_id)
        return await self._stores.runs.latest(project_id)

    async def spawn(self, project_id: str, order: SpawnOrder, *, key: str) -> str:
        """Start writers, in the running run or in a new one, and return the run id."""
        repos = await self._repositories.for_project(project_id)
        async with self._commands[project_id]:
            plan = await repos.plan.get()
            DeckGenerator.require_ready(plan)
            run = await self._current(project_id)
            running = run is not None and run.status == "running"
            if run is not None and key in run.commands:
                return run.id
            order = await self._as_build(repos, plan, order, run if running else None)
            await self._require_allowed(repos, order, run)
            if not order.is_full:
                await self._require_slides(repos, plan, order, run if running else None)
            command = Command(
                kind="spawn",
                run_id=run.id if run is not None and running else uuid4().hex,
                order=order,
                drafts=plan.drafts_from(order.new_slides, added=True),
            )
            await self._send(repos, command, key)
            latest = await self._current(project_id)
            return latest.id if latest else command.run_id

    @staticmethod
    async def _as_build(
        repos: Repos, plan: Plan, order: SpawnOrder, running: Run | None
    ) -> SpawnOrder:
        """With no deck yet, an order for slides of the plan is the order to build it."""
        if not order.slide_ids or running is not None or await repos.deck.find() is not None:
            return order
        for slide_id in order.slide_ids:
            if plan.slide(slide_id) is None:
                raise SlideNotFoundError(slide_id)
        return order.model_copy(update={"slide_ids": []})

    async def _require_allowed(self, repos: Repos, order: SpawnOrder, run: Run | None) -> None:
        """Refuse what would undo the words or the work of the user."""
        if order.is_full and run is not None and run.status == "running" and run.full:
            raise DeckBeingWrittenError
        if order.request:
            return
        if run is not None and run.status == "cancelled":
            raise RunCancelledError
        if order.is_full and await repos.deck.find() is not None:
            raise UnaskedRedrawError

    @staticmethod
    async def _require_slides(
        repos: Repos, plan: Plan, order: SpawnOrder, running: Run | None
    ) -> None:
        """Each slide of the order is in the plan, and in the deck or in the running run."""
        deck = await repos.deck.find()
        if deck is None and running is None:  # new slides only: there is no deck to add them to
            raise DeckMissingError
        for slide_id in [*order.slide_ids, order.after_id]:
            if slide_id is None:
                continue
            drawn = deck is not None and deck.index_of(slide_id) is not None
            if plan.slide(slide_id) is None or not (
                drawn or (running is not None and running.find(slide_id) is not None)
            ):
                raise SlideNotFoundError(slide_id)

    async def steer(
        self, project_id: str, text: str, slide_ids: list[str], *, restart: bool, key: str
    ) -> list[str]:
        """Pass the words of the user to writers of the running run, and return their slides."""
        repos = await self._repositories.for_project(project_id)
        async with self._commands[project_id]:
            run = await self._current(project_id)
            if run is None or run.status != "running":
                raise NoRunningWriterError
            targets = slide_ids or [t.slide_id for t in run.slides if t.hold is None]
            for slide_id in targets:
                if run.find(slide_id) is None:
                    raise SlideNotFoundError(slide_id)
            command = Command(kind="steer", slide_ids=targets, text=text, restart=restart)
            await self._send(repos, command, key)
            return targets

    async def close_tasks(self, project_id: str, slide_ids: list[str], *, key: str) -> None:
        """Accept held slides as they are. Without ``slide_ids``, stop the running run."""
        repos = await self._repositories.for_project(project_id)
        async with self._commands[project_id]:
            await self._send(repos, Command(kind="close", slide_ids=slide_ids), key)

    async def cancel(self, project_id: str) -> Run | None:
        """Stop the running run. The slides that it wrote stay in the run."""
        repos = await self._repositories.for_project(project_id)
        async with self._commands[project_id]:
            await self._send(repos, Command(kind="cancel"), uuid4().hex)
            return await self._stores.runs.latest(project_id)

    async def retry(self, project_id: str) -> Run | None:
        """Write the held slides of the latest run again."""
        repos = await self._repositories.for_project(project_id)
        async with self._commands[project_id]:
            run = await self._current(project_id)
            deck = await repos.deck.find()
            if run is not None and run.status == "done" and run.held and deck is not None:
                run.retry(deck)
                await self._launch(run, repos)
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
        writers = run.status if run else "not started"
        lines = {"deck": f"theme {plan.effective_theme}, writers {writers}"}
        # A line of the state: the deck agent gets it once, and again only when it changes.
        if directives := (await repos.memory.get()).directives:
            lines["directives"] = "for every slide: " + " / ".join(directives)
        for slide in plan.slides:
            task = run.find(slide.id) if run else None
            line = f"{slide.title} - {slide.purpose}"
            if slide.content.image:
                line += f" (image: {slide.content.image})"
            if task is not None:
                line += f" | {task.status}"
                if task.report and task.report.reason:
                    line += f" | {task.report.reason}"
            lines[slide.id] = " ".join(line.split())  # one line for each slide
        return lines

    async def reports(self, project_id: str) -> dict[int, str]:
        pending = await self._stores.inbox.pending(project_id, ORCHESTRATOR)
        return {m.id: m.body for m in pending}

    async def ack(self, ids: list[int]) -> None:
        await self._stores.inbox.ack(ids)

    async def tick(self) -> None:
        """Act on each writer that was silent for too long."""
        for project_id, (worker, _) in list(self._workers.items()):
            async with self._commands[project_id]:
                for slide_id, beat in list(worker.beats.items()):
                    if self._clock() - beat > limits.SILENCE_SECONDS.value:
                        await worker.stall(slide_id)

    async def resume(self) -> None:
        for project_id in await self._stores.inbox.projects_with(JOBS):
            try:
                repos = await self._repositories.for_project(project_id)
                async with self._commands[project_id]:
                    await self._deliver(repos)
            except Exception:  # one project must not stop the others
                logger.exception("command_failed", project_id=project_id)
        for run in await self._stores.runs.running():
            if run.project_id not in self._workers:
                with suppress(AppError):
                    await self._spawn(run, await self._repositories.for_project(run.project_id))
        for project_id in await self._stores.inbox.projects_with(ORCHESTRATOR):
            self._wake(project_id)
        self._ticker = asyncio.create_task(self._tick_forever())

    async def shutdown(self) -> None:
        if self._ticker is not None:
            self._ticker.cancel()
        for project_id in list(self._workers):
            await self._stop(project_id)

    async def _tick_forever(self) -> None:
        while True:
            await asyncio.sleep(limits.TICK_SECONDS.value)
            try:
                await self.tick()
            except Exception:
                logger.exception("tick_failed")

    async def _current(self, project_id: str) -> Run | None:
        """The latest run, as the object that its writers change while it runs."""
        worker = self._worker(project_id)
        if worker is not None and worker.run.status == "running":
            return worker.run
        return await self._stores.runs.latest(project_id)

    async def _send(self, repos: Repos, command: Command, key: str) -> None:
        await self._stores.inbox.post(
            repos.project_id, JOBS, key=key, body=command.model_dump_json()
        )
        await self._deliver(repos)

    async def _deliver(self, repos: Repos) -> None:
        """Do the commands that wait. One that can never work is dropped, and it raises."""
        for message in await self._stores.inbox.pending(repos.project_id, JOBS):
            command = Command.model_validate_json(message.body)
            try:
                match command.kind:
                    case "spawn":
                        await self._apply_spawn(repos, command, message.key)
                    case "steer":
                        await self._apply_steer(repos, command, message.key)
                    case "close":
                        await self._apply_close(repos, command.slide_ids)
                    case "cancel":
                        await self._apply_cancel(repos)
            except Exception as error:
                # Dropped: a command that stays first would block every later one.
                await self._stores.inbox.ack([message.id])
                if not isinstance(error, AppError):
                    await self._stores.inbox.post(
                        repos.project_id,
                        ORCHESTRATOR,
                        key=f"command:{message.key}",
                        body=f"deck failed: the {command.kind} command did not run",
                    )
                raise
            await self._stores.inbox.ack([message.id])

    async def _apply_spawn(self, repos: Repos, command: Command, key: str) -> None:
        plan = await repos.plan.get()
        previous = await self._current(repos.project_id)
        if previous is not None and key in previous.commands:
            return
        deck = await repos.deck.find()
        run = previous
        if run is None or run.status != "running":
            held = [t.model_copy(update={"merged": True}) for t in run.held] if run else []
            run = Run(
                id=command.run_id,
                project_id=repos.project_id,
                full=False,
                base=deck,
                theme=plan.effective_theme,
                slides=held,
            )
        order = command.order
        if drafts := [d for d in command.drafts if plan.slide(d.id) is None]:
            plan = await repos.plan.commit(plan.with_slides_inserted(drafts, order.after_id))
            run.added += [d.id for d in drafts]
        worker = self._worker(repos.project_id)
        ids = [*order.slide_ids, *(d.id for d in command.drafts)]
        queued = ids or [s.id for s in plan.slides]
        for slide_id in queued:
            old = run.find(slide_id) or (previous.find(slide_id) if previous else None)
            task = SlideTask(
                slide_id=slide_id,
                instruction=order.instruction,
                current="" if order.is_full else self._current_html(run, deck, old, slide_id),
                messages=self._messages(order.request, old, same_run=run is previous),
                blocked_by=old.blocked_by if old and run is previous else [],
            )
            if old is not None:
                task.round, task.stalls = old.round + 1, old.stalls
                task.refusal, task.repeats = old.refusal, old.repeats
            run.put(task)
            if worker is not None:
                worker.drop(slide_id)
        run.rebase(deck, queued)
        await self._stores.questions.close(repos.project_id, queued)
        if order.is_full:
            run.full = True
            run.link_summary(plan)
        run.commands.append(key)
        await self._launch(run, repos)

    @staticmethod
    def _current_html(run: Run, deck: Deck | None, old: SlideTask | None, slide_id: str) -> str:
        """The HTML that a rewrite changes: the newest of the run, or the hand edit."""
        if old and old.made and not old.merged and not old.hold and not run.edited(deck, slide_id):
            return old.made.slide.html
        shown = deck.slide(slide_id) if deck else None
        return shown.html if shown else ""

    @staticmethod
    def _messages(request: str, old: SlideTask | None, *, same_run: bool) -> list[str]:
        """The words of the user for a queued slide. Within one run none of them is lost."""
        if old is None or (request and not same_run):
            return [request] if request else []
        return [*old.messages, *([request] if request and request not in old.messages else [])]

    async def _apply_steer(self, repos: Repos, command: Command, key: str) -> None:
        run = await self._current(repos.project_id)
        if run is None or run.status != "running":
            return
        worker = self._worker(repos.project_id)
        deck = await repos.deck.find()
        for slide_id in command.slide_ids:
            task = run.find(slide_id)
            if task is None:
                continue
            await self._stores.inbox.post(
                repos.project_id, f"writer:{slide_id}", key=f"{key}:{slide_id}", body=command.text
            )
            shown = deck.slide(slide_id) if deck else None
            edited = task.hold is None and shown is not None and run.edited(deck, slide_id)
            if edited:  # the words are about the slide that the user changed
                task.write_again(shown.html)
                run.rebase(deck, [slide_id])
            elif task.made is not None and task.hold is None:  # written: write it again
                task.write_again(task.made.slide.html)
            if (command.restart or edited) and worker is not None:
                worker.drop(slide_id)
        await self._stores.runs.save(run)
        if worker is not None:
            worker.changed()

    async def _apply_close(self, repos: Repos, slide_ids: list[str]) -> None:
        run = await self._current(repos.project_id)
        if run is None:
            return
        if not slide_ids and run.status == "running":
            return await self._apply_cancel(repos)
        plan = await repos.plan.get()
        worker = self._worker(repos.project_id)
        for slide_id in slide_ids or [t.slide_id for t in run.held]:
            self._close_task(run, plan, slide_id)
            if worker is not None:
                worker.drop(slide_id)
            await self._stores.questions.close(repos.project_id, [slide_id])
        await self._stores.runs.save(run)

    @staticmethod
    def _close_task(run: Run, plan: Plan, slide_id: str) -> None:
        """Stop the work on a slide. A slide that the deck does not have keeps a plain one."""
        task, draft = run.find(slide_id), plan.slide(slide_id)
        if task is None or draft is None:
            raise SlideNotFoundError(slide_id)
        if task.made is None and run.base is not None and run.base.slide(slide_id) is not None:
            run.slides.remove(task)
            return
        task.made = task.made or DeckGenerator.stand_in(draft)
        task.hold, task.report = None, None

    async def _apply_cancel(self, repos: Repos) -> None:
        await self._stop(repos.project_id)
        await self._stores.inbox.discard(repos.project_id)
        await self._stores.questions.close(repos.project_id)
        run = await self._current(repos.project_id)
        if run is None or run.status != "running":
            return
        run.status = "cancelled"
        deck = await repos.deck.find()
        plan = await repos.plan.get()
        for slide_id in run.added:  # a new slide that the deck never got leaves the plan too
            if plan.slide(slide_id) and (deck is None or deck.slide(slide_id) is None):
                plan = await repos.plan.remove_slide(slide_id)
        await self._stores.runs.save(run)
        await repos.project.set_phase(await repos.deck.resting_phase())

    async def _launch(self, run: Run, repos: Repos) -> None:
        await self._stores.runs.save(run)
        if run.full:
            await repos.project.set_phase("generating")  # the client sees it as soon as we return
        worker = self._worker(run.project_id)
        if worker is not None and worker.run is run:
            worker.changed()
        else:  # a new run; a worker of an earlier one is on its way out
            await self._spawn(run, repos)

    def _worker(self, project_id: str) -> RunWorker | None:
        entry = self._workers.get(project_id)
        return entry[0] if entry else None

    async def _spawn(self, run: Run, repos: Repos) -> None:
        worker = RunWorker(
            run,
            repos,
            self._writer,
            stores=self._stores,
            project_lock=self._locks[run.project_id],
            command_lock=self._commands[run.project_id],
            limits=self._limits,
            clock=self._clock,
            wake=self._wake,
        )
        task = asyncio.create_task(self._execute(worker, repos))
        self._workers[run.project_id] = (worker, task)

    async def _stop(self, project_id: str) -> None:
        entry = self._workers.pop(project_id, None)
        if entry is not None:
            entry[1].cancel()
            await asyncio.wait([entry[1]])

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
