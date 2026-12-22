from decks.agents.deck.models import Report
from decks.agents.deck.services.generator import DeckGenerator
from decks.jobs.models import ORCHESTRATOR, HoldCode, Question, Run, SlideTask
from decks.jobs.repos import JobStores
from decks.models.plan import PlannedSlide


class TaskOutcomes:
    """Record why a slide of the run cannot go on, and tell the orchestrator or the user."""

    def __init__(self, run: Run, stores: JobStores) -> None:
        self._run = run
        self._stores = stores

    async def hold(
        self,
        task: SlideTask,
        draft: PlannedSlide,
        code: HoldCode,
        reason: str,
        *,
        report: Report | None = None,
    ) -> None:
        self.mark_held(task, draft, code, reason, report=report)
        await self.report(task)

    def mark_held(
        self,
        task: SlideTask,
        draft: PlannedSlide,
        code: HoldCode,
        reason: str,
        *,
        report: Report | None = None,
    ) -> None:
        """Hold the slide. One that the deck does not have yet gets a plain slide."""
        task.hold = code
        task.report = report or Report(status="failed", reason=reason)
        there = self._run.base.slide(draft.id) if self._run.base else None
        stays = there is not None and (there.edited or not self._run.full)
        task.made = None if stays else DeckGenerator.stand_in(draft)

    async def report(self, task: SlideTask) -> None:
        assert task.report is not None
        await self._stores.inbox.post(
            self._run.project_id,
            ORCHESTRATOR,
            key=f"{self._run.id}:{task.slide_id}:{task.round}:{task.stalls}:{task.report.status}",
            body=f"{task.slide_id} {task.report.status}: {task.report.reason}",
        )

    async def ask(self, task: SlideTask, text: str, options: list[str] | None = None) -> None:
        question = Question(text=text, options=options or [], slide_id=task.slide_id)
        await self._stores.questions.ask(self._run.project_id, question)
