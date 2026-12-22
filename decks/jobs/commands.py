"""Do what the orchestrator or the user asked the writers to do.

A command is a message of the inbox first, and it is acked when it is done, so a restart does
not lose it. To add a command: a kind in ``Command``, a handler here and a method in
``DeckJobs``.
"""

from decks.agents.deck.services.generator import DeckGenerator
from decks.exceptions import AppError
from decks.jobs.models import JOBS, ORCHESTRATOR, Command, Run
from decks.jobs.pool import WorkerPool
from decks.jobs.repos import JobStores
from decks.models.plan import Plan
from decks.repos import Repos
from decks.repos.exceptions import SlideNotFoundError


class CommandRunner:
    """Apply the commands of one project, in order. The caller holds the lock of the commands."""

    def __init__(self, stores: JobStores, pool: WorkerPool) -> None:
        self._stores = stores
        self._pool = pool

    async def send(self, repos: Repos, command: Command, key: str) -> None:
        await self._stores.inbox.post(
            repos.project_id, JOBS, key=key, body=command.model_dump_json()
        )
        await self.deliver(repos)

    async def deliver(self, repos: Repos) -> None:
        """Do the commands that wait. One that can never work is dropped, and it raises."""
        for message in await self._stores.inbox.pending(repos.project_id, JOBS):
            command = Command.model_validate_json(message.body)
            try:
                await self._apply(repos, command, message.key)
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

    async def _apply(self, repos: Repos, command: Command, key: str) -> None:
        match command.kind:
            case "spawn":
                await self._apply_spawn(repos, command, key)
            case "steer":
                await self._apply_steer(repos, command, key)
            case "close":
                await self._apply_close(repos, command.slide_ids)
            case "cancel":
                await self._apply_cancel(repos)

    async def _apply_spawn(self, repos: Repos, command: Command, key: str) -> None:
        plan = await repos.plan.get()
        previous = await self._pool.current(repos.project_id)
        if previous is not None and key in previous.commands:
            return
        deck = await repos.deck.find()
        run = previous
        if run is None or run.status != "running":
            run = Run.after(
                previous,
                run_id=command.run_id,
                project_id=repos.project_id,
                base=deck,
                theme=plan.effective_theme,
            )
        order = command.order
        if drafts := [d for d in command.drafts if plan.slide(d.id) is None]:
            plan = await repos.plan.commit(plan.with_slides_inserted(drafts, order.after_id))
            run.added += [d.id for d in drafts]
        worker = self._pool.worker(repos.project_id)
        ids = [*order.slide_ids, *(d.id for d in command.drafts)]
        kept = deck.edited_ids if deck else []  # a rebuild leaves what the user edited
        queued = ids or [s.id for s in plan.slides if s.id not in kept]
        freed = [t.slide_id for t in run.held if order.is_full and t.slide_id in kept]
        run.slides = [t for t in run.slides if t.slide_id not in freed]
        for slide_id in queued:
            run.queue(slide_id, order, deck, previous)
            if worker is not None:
                worker.drop(slide_id)
        run.rebase(deck, queued)
        await self._stores.questions.close(repos.project_id, [*queued, *freed])
        if order.is_full:
            run.full = True
            run.link_summary(plan)
        run.commands.append(key)
        await self._pool.launch(run, repos)

    async def _apply_steer(self, repos: Repos, command: Command, key: str) -> None:
        run = await self._pool.current(repos.project_id)
        if run is None or run.status != "running":
            return
        worker = self._pool.worker(repos.project_id)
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
                task.write_again(task.made.html)
            if (command.restart or edited) and worker is not None:
                worker.drop(slide_id)
        await self._stores.runs.save(run)
        if worker is not None:
            worker.changed()

    async def _apply_close(self, repos: Repos, slide_ids: list[str]) -> None:
        run = await self._pool.current(repos.project_id)
        if run is None:
            return
        if not slide_ids and run.status == "running":
            return await self._apply_cancel(repos)
        plan = await repos.plan.get()
        worker = self._pool.worker(repos.project_id)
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
        await self._pool.stop(repos.project_id)
        await self._stores.inbox.discard(repos.project_id)
        await self._stores.questions.close(repos.project_id)
        run = await self._pool.current(repos.project_id)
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
