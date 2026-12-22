"""One writer on one slide of a run: brief it, write, and keep the slide or hold it."""

import asyncio
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from functools import partial

import structlog
from openai import APIConnectionError, InternalServerError, RateLimitError

from decks import limits
from decks.agents.deck.models import Report, SlideBrief, WrittenSlide
from decks.agents.deck.services.generator import DeckGenerator
from decks.agents.deck.services.writer import SlideWriter
from decks.agents.exceptions import ModelUnavailableError, SlideReportedError
from decks.agents.usage import UsageMeter
from decks.jobs.exceptions import TaskCycleError
from decks.jobs.models import HoldCode, Question, Run, SlideTask
from decks.jobs.outcomes import TaskOutcomes
from decks.jobs.repos import JobStores
from decks.models.plan import Plan, PlannedSlide
from decks.models.slides import Slide
from decks.repos import Repos
from decks.repos.exceptions import TokenBudgetExceededError
from decks.slides.models import SlideHtml

logger = structlog.get_logger()

TRANSIENT_ERRORS = (
    APIConnectionError,
    InternalServerError,
    RateLimitError,
    ModelUnavailableError,
)

BUDGET_QUESTION = "Slide {slide_id} đã hết ngân sách token. Bạn muốn làm gì?"
REPEATED_QUESTION = "Slide {slide_id} vẫn lỗi như cũ sau nhiều lần viết: {errors}. Làm gì tiếp?"
BUDGET_OPTIONS = ["Viết lại", "Giữ nguyên"]


@dataclass(frozen=True)
class RunLimits:
    retry_seconds: float  # how long a slide waits for a failing model service
    run_tokens: int
    task_tokens: int


class RunBudget:
    """The token caps of a run, with the writes that are under way."""

    def __init__(self, run: Run, repos: Repos, limits: RunLimits) -> None:
        self._run = run
        self._repos = repos
        self._limits = limits
        self.meters: set[UsageMeter] = set()

    async def ensure(self, task: SlideTask, meter: UsageMeter) -> None:
        """Raise when the project, the run or the task used up its tokens."""
        pending = UsageMeter().total
        for other in self.meters:  # the tokens of the slides in flight that are not stored yet
            pending = pending.plus(other.total)
        await self._repos.usage.ensure_available(pending)
        for used, limit in (
            (task.tokens + meter.total.total, self._limits.task_tokens),
            (self._run.tokens + pending.total, self._limits.run_tokens),
        ):
            if used >= limit:
                raise TokenBudgetExceededError(self._run.project_id, used, limit)


class SlideAttempt:
    """Write the slides of one run, one call for each. It changes the task, never the deck."""

    def __init__(
        self,
        run: Run,
        repos: Repos,
        writer: SlideWriter,
        *,
        stores: JobStores,
        outcomes: TaskOutcomes,
        limits: RunLimits,
        clock: Callable[[], float],
    ) -> None:
        self.beats: dict[str, float] = {}  # by slide, while a model call or a render is under way
        self._run = run
        self._repos = repos
        self._writer = writer
        self._stores = stores
        self._outcomes = outcomes
        self._limits = limits
        self._clock = clock
        self._budget = RunBudget(run, repos, limits)

    async def write(self, task: SlideTask, draft: PlannedSlide) -> None:
        task.reviewing = False  # left over when the process died during a review
        if task.starts >= limits.CRASH_STARTS.value:
            reason = "the process stopped"
            return await self._outcomes.hold(task, draft, HoldCode.CRASHED, reason)
        task.starts += 1
        try:
            await self._stores.runs.save(self._run)
            await self._make(task, draft)
        except asyncio.CancelledError:
            task.starts -= 1  # a clean stop is not a crash
            await self._stores.runs.save(self._run)
            raise
        except SlideReportedError as error:
            await self._reported(task, draft, error)
        except TokenBudgetExceededError as error:
            text = BUDGET_QUESTION.format(slide_id=task.slide_id)
            await self._outcomes.ask(task, text, BUDGET_OPTIONS)
            await self._outcomes.hold(task, draft, HoldCode.BUDGET, str(error))
        except TRANSIENT_ERRORS as error:
            await self._outcomes.hold(task, draft, HoldCode.PROVIDER, type(error).__name__)
        except Exception as error:
            logger.exception("slide_failed", run_id=self._run.id, slide_id=draft.id)
            await self._outcomes.hold(task, draft, HoldCode.ERROR, type(error).__name__)

    async def _make(self, task: SlideTask, draft: PlannedSlide) -> None:
        """Write the slide, and again while the user says something new about it."""
        meter = UsageMeter()
        generator = DeckGenerator(
            self._repos,
            self._writer,
            meter=meter,
            budget_check=partial(self._budget.ensure, task, meter),
        )
        inbox, recipient = self._stores.inbox, f"writer:{task.slide_id}"
        self._budget.meters.add(meter)
        try:
            notes = await inbox.pending(self._run.project_id, recipient)
            brief = await self._brief(task, draft.id, [n.body for n in notes])
            task.route = self._writer.route(brief).reason  # kept when the write fails
            written = await self._write_with_retries(generator, task, brief, meter)
        finally:
            self._budget.meters.discard(meter)
        # Saved before the ack, so that a stop between the two does not lose the words.
        task.messages = brief.messages
        await self._stores.runs.save(self._run)
        await inbox.ack([n.id for n in notes])
        # Words that came during the write mean one more write, also those that come while
        # the slide is settled.
        if not await inbox.pending(self._run.project_id, recipient):
            await self._settle(task, written)
        if await inbox.pending(self._run.project_id, recipient):
            task.write_again(written.html.text)

    async def _brief(self, task: SlideTask, slide_id: str, notes: list[str]) -> SlideBrief:
        plan = await self._repos.plan.get()
        draft = plan.slide(slide_id)
        assert draft is not None  # a deleted slide loses its task
        return SlideBrief.of(
            plan,
            draft,
            await self._repos.assets.uploads(),
            instruction=task.instruction,
            current_html=task.current,
            messages=[*task.messages, *(n for n in notes if n not in task.messages)],
            takeaways=await self._takeaways(plan, task.blocked_by),
            directives=(await self._repos.memory.get()).directives,
        )

    async def _takeaways(self, plan: Plan, slide_ids: list[str]) -> list[str]:
        """What the slides that a task waited for say."""
        deck = await self._repos.deck.find()
        lines = []
        for slide_id in slide_ids:
            draft, task = plan.slide(slide_id), self._run.find(slide_id)
            if draft is None:
                continue
            slide = task.made if task else None
            if slide is None and deck is not None:
                slide = deck.slide(slide_id)
            said = SlideHtml(text=slide.html).takeaway if slide else ""
            lines.append(f"{draft.title}: {said or draft.content.summary}")
        return lines

    async def _write_with_retries(
        self, generator: DeckGenerator, task: SlideTask, brief: SlideBrief, meter: UsageMeter
    ) -> WrittenSlide:
        """Wait and try again while the model service fails, for at most ``retry_seconds``."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self._limits.retry_seconds
        delay = limits.FIRST_RETRY_SECONDS.value
        while True:
            try:
                return await generator.write(
                    brief,
                    beat=partial(self._beat, task.slide_id),
                    reviewing=partial(self._reviewing, task),
                )
            except TRANSIENT_ERRORS:
                if loop.time() + delay > deadline:
                    raise
            finally:
                self.beats.pop(task.slide_id, None)  # waiting to try again is not silence
                used = meter.take()
                task.tokens += used.total
                self._run.tokens += used.total
                # Shielded: the meter is empty now, so a cancel must not stop the write.
                await asyncio.shield(self._repos.usage.record(used))
            await asyncio.sleep(delay)
            delay = min(delay * 2, limits.MAX_RETRY_SECONDS.value)

    @asynccontextmanager
    async def _reviewing(self, task: SlideTask) -> AsyncGenerator[None]:
        task.reviewing = True
        try:
            await self._stores.runs.save(self._run)
            yield
        finally:
            task.reviewing = False
            await self._stores.runs.save(self._run)

    def _beat(self, slide_id: str) -> None:
        self.beats[slide_id] = self._clock()

    async def _settle(self, task: SlideTask, written: WrittenSlide) -> None:
        """Keep the slide, and report the errors that remain in it."""
        slide = Slide(id=task.slide_id, html=written.html.text)
        task.made = slide
        task.route = written.route or task.route
        if written.review is not None:
            for question in Question.of_review(slide.id, written.review):
                await self._stores.questions.ask(self._run.project_id, question)
        errors = "; ".join(sorted(f"[{i.code}] {i.message}" for i in written.errors))
        if not errors:
            task.report, task.refusal, task.repeats = Report(status="finished"), "", 0
            return
        task.repeats = task.repeats + 1 if errors == task.refusal else 1
        task.refusal = errors
        task.report = Report(status="needs_orchestrator", reason=f"errors remain: {errors}")
        if task.repeats >= limits.SAME_ERRORS.value:  # writing it again would give the same
            text = REPEATED_QUESTION.format(slide_id=slide.id, errors=errors)
            return await self._outcomes.ask(task, text)
        await self._outcomes.report(task)

    async def _reported(
        self, task: SlideTask, draft: PlannedSlide, error: SlideReportedError
    ) -> None:
        """Do what the report of the writer asks for."""
        report = Report.model_validate(
            {"status": error.status, "reason": error.reason, "slide_ids": error.slide_ids}
        )
        code = HoldCode.REPORT
        if report.status == "needs_human":
            await self._outcomes.ask(task, report.reason)
            code = HoldCode.QUESTION
        if report.status == "waiting_for" and await self._wait_for(task, report.slide_ids):
            task.report, task.starts = report, 0
            return
        await self._outcomes.hold(task, draft, code, report.reason, report=report)

    async def _wait_for(self, task: SlideTask, slide_ids: list[str]) -> bool:
        """Block the task until the slides are written. False when that cannot change anything."""
        plan = await self._repos.plan.get()
        if any(plan.slide(i) is None for i in slide_ids):
            return False
        try:
            return any([self._run.link(i, task.slide_id) for i in slide_ids])
        except TaskCycleError:
            return False
