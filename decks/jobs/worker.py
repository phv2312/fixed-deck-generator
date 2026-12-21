import asyncio
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager, nullcontext
from dataclasses import dataclass
from functools import partial

import structlog
from openai import APIConnectionError, InternalServerError, RateLimitError

from decks.agents.deck.models import MadeSlide, Report, SlideBrief, WrittenSlide
from decks.agents.deck.services.generator import DeckGenerator
from decks.agents.deck.services.writer import SlideWriter
from decks.agents.exceptions import SlideReportedError
from decks.agents.usage import UsageMeter
from decks.jobs.exceptions import TaskCycleError
from decks.jobs.models import ORCHESTRATOR, HoldCode, Question, Run, SlideTask
from decks.jobs.repos import JobStores
from decks.models.plan import Plan, PlannedSlide
from decks.models.slides import Deck, Slide
from decks.repos import Repos
from decks.repos.exceptions import TokenBudgetExceededError
from decks.slides.exceptions import ChromeFailedError
from decks.slides.models import SlideHtml

logger = structlog.get_logger()

MAX_STARTS = 3  # a slide that was writing when the process died is tried this many times
MAX_REPEATS = 3  # the same errors this often: stop writing and ask the user
FIRST_RETRY_SECONDS = 2.0
MAX_RETRY_SECONDS = 60.0
TRANSIENT_ERRORS = (APIConnectionError, InternalServerError, RateLimitError)

BUDGET_QUESTION = "Slide {slide_id} đã hết ngân sách token. Bạn muốn làm gì?"
STALLED_QUESTION = "Trợ lý viết slide {slide_id} liên tục không phản hồi. Bạn muốn làm gì?"
REPEATED_QUESTION = "Slide {slide_id} vẫn lỗi như cũ sau nhiều lần viết: {errors}. Làm gì tiếp?"
KEPT_QUESTION = "Bạn đã sửa slide {slide_id} trong lúc viết lại, nên bản của bạn được giữ. Đổi ý?"
ASKED_QUESTION = "Người kiểm tra hỏi về slide {slide_id}: {problem}"
BUDGET_OPTIONS = ["Viết lại", "Giữ nguyên"]


@dataclass(frozen=True)
class RunLimits:
    retry_seconds: float  # how long a slide waits for a failing model service
    run_tokens: int
    task_tokens: int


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
        self.beats: dict[str, float] = {}  # by slide, while a model call or a render is under way
        self._repos = repos
        self._writer = writer
        self._stores = stores
        self._project_lock = project_lock
        self._command_lock = command_lock
        self._limits = limits
        self._clock = clock
        self._wake = wake
        self._active: dict[str, asyncio.Task[None]] = {}
        self._tasks: set[asyncio.Task[None]] = set()  # also those that are stopping
        self._meters: set[UsageMeter] = set()
        self._changed = asyncio.Event()
        # After a crash, write one slide at a time, so that only the slide at fault counts it.
        crashed = any(t.starts and not t.settled for t in run.slides)
        self._careful = asyncio.Lock() if crashed else None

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
            self._mark_held(task, draft, code, "the writer is silent")
        self.drop(slide_id)
        if task.hold is None:
            return
        if task.hold is HoldCode.QUESTION:
            await self._ask(task, STALLED_QUESTION.format(slide_id=slide_id))
        else:
            await self._report(task)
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
                await self._attempt(task, draft)
            finally:
                self.beats.pop(task.slide_id, None)
        await self._stores.runs.save(self.run)

    async def _attempt(self, task: SlideTask, draft: PlannedSlide) -> None:
        task.reviewing = False  # left over when the process died during a review
        if task.starts >= MAX_STARTS:
            return await self._hold(task, draft, HoldCode.CRASHED, "the process stopped")
        task.starts += 1
        try:
            await self._stores.runs.save(self.run)
            await self._make(task, draft)
        except asyncio.CancelledError:
            task.starts -= 1  # a clean stop is not a crash
            await self._stores.runs.save(self.run)
            raise
        except SlideReportedError as error:
            await self._reported(task, draft, error)
        except TokenBudgetExceededError as error:
            await self._ask(task, BUDGET_QUESTION.format(slide_id=task.slide_id), BUDGET_OPTIONS)
            await self._hold(task, draft, HoldCode.BUDGET, str(error))
        except TRANSIENT_ERRORS as error:
            await self._hold(task, draft, HoldCode.PROVIDER, type(error).__name__)
        except Exception as error:
            logger.exception("slide_failed", run_id=self.run.id, slide_id=draft.id)
            await self._hold(task, draft, HoldCode.ERROR, type(error).__name__)

    async def _make(self, task: SlideTask, draft: PlannedSlide) -> None:
        """Write the slide, and again while the user says something new about it."""
        meter = UsageMeter()
        generator = DeckGenerator(
            self._repos.plan,
            self._repos.deck,
            self._repos.assets,
            self._repos.review,
            self._writer,
            meter=meter,
            budget_check=partial(self._ensure_budget, task, meter),
        )
        inbox, recipient = self._stores.inbox, f"writer:{task.slide_id}"
        self._meters.add(meter)
        try:
            notes = await inbox.pending(self.run.project_id, recipient)
            brief = await self._brief(task, draft.id, [n.body for n in notes])
            written = await self._write_with_retries(generator, task, brief, meter)
        finally:
            self._meters.discard(meter)
        # Saved before the ack, so that a stop between the two does not lose the words.
        task.messages = brief.messages
        await self._stores.runs.save(self.run)
        await inbox.ack([n.id for n in notes])
        # Words that came during the write mean one more write, also those that come while
        # the slide is settled.
        if not await inbox.pending(self.run.project_id, recipient):
            await self._settle(task, written)
        if await inbox.pending(self.run.project_id, recipient):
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
        )

    async def _takeaways(self, plan: Plan, slide_ids: list[str]) -> list[str]:
        """What the slides that a task waited for say."""
        deck = await self._repos.deck.find()
        lines = []
        for slide_id in slide_ids:
            draft, task = plan.slide(slide_id), self.run.find(slide_id)
            if draft is None:
                continue
            slide = task.made.slide if task and task.made else None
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
        delay = FIRST_RETRY_SECONDS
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
                self.run.tokens += used.total
                # Shielded: the meter is empty now, so a cancel must not stop the write.
                await asyncio.shield(self._repos.usage.record(used))
            await asyncio.sleep(delay)
            delay = min(delay * 2, MAX_RETRY_SECONDS)

    @asynccontextmanager
    async def _reviewing(self, task: SlideTask) -> AsyncGenerator[None]:
        task.reviewing = True
        try:
            await self._stores.runs.save(self.run)
            yield
        finally:
            task.reviewing = False
            await self._stores.runs.save(self.run)

    def _beat(self, slide_id: str) -> None:
        self.beats[slide_id] = self._clock()

    async def _ensure_budget(self, task: SlideTask, meter: UsageMeter) -> None:
        """Raise when the project, the run or the task used up its tokens."""
        pending = UsageMeter().total
        for other in self._meters:  # the tokens of the slides in flight that are not stored yet
            pending = pending.plus(other.total)
        await self._repos.usage.ensure_available(pending)
        for used, limit in (
            (task.tokens + meter.total.total, self._limits.task_tokens),
            (self.run.tokens + pending.total, self._limits.run_tokens),
        ):
            if used >= limit:
                raise TokenBudgetExceededError(self.run.project_id, used, limit)

    async def _settle(self, task: SlideTask, written: WrittenSlide) -> None:
        """Keep the slide, and report the errors that remain in it."""
        slide = Slide(id=task.slide_id, html=written.html.text)
        task.made = MadeSlide(slide=slide)
        for finding in written.verdict.findings if written.verdict else []:
            if finding.kind == "ask":
                text = ASKED_QUESTION.format(slide_id=slide.id, problem=finding.problem)
                await self._ask(task, text)
        errors = "; ".join(sorted(f"[{i.code}] {i.message}" for i in written.errors))
        if not errors:
            task.report, task.refusal, task.repeats = Report(status="finished"), "", 0
            return
        task.repeats = task.repeats + 1 if errors == task.refusal else 1
        task.refusal = errors
        task.report = Report(status="needs_orchestrator", reason=f"errors remain: {errors}")
        if task.repeats >= MAX_REPEATS:  # writing it again would give the same
            await self._ask(task, REPEATED_QUESTION.format(slide_id=slide.id, errors=errors))
            return
        await self._report(task)

    async def _reported(
        self, task: SlideTask, draft: PlannedSlide, error: SlideReportedError
    ) -> None:
        report = Report.model_validate(
            {"status": error.status, "reason": error.reason, "slide_ids": error.slide_ids}
        )
        if report.status == "needs_human":
            await self._ask(task, report.reason)
            return await self._hold(task, draft, HoldCode.QUESTION, report.reason, report=report)
        if report.status == "waiting_for" and await self._wait_for(task, report.slide_ids):
            task.report, task.starts = report, 0
            return
        await self._hold(task, draft, HoldCode.REPORT, report.reason, report=report)

    async def _wait_for(self, task: SlideTask, slide_ids: list[str]) -> bool:
        """Block the task until the slides are written. False when that cannot change anything."""
        plan = await self._repos.plan.get()
        if any(plan.slide(i) is None for i in slide_ids):
            return False
        try:
            return any([self.run.link(i, task.slide_id) for i in slide_ids])
        except TaskCycleError:
            return False

    async def _hold(
        self,
        task: SlideTask,
        draft: PlannedSlide,
        code: HoldCode,
        reason: str,
        *,
        report: Report | None = None,
    ) -> None:
        self._mark_held(task, draft, code, reason, report=report)
        await self._report(task)

    def _mark_held(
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
        in_deck = self.run.base is not None and self.run.base.slide(draft.id) is not None
        task.made = DeckGenerator.stand_in(draft) if self.run.full or not in_deck else None

    async def _report(self, task: SlideTask) -> None:
        assert task.report is not None
        await self._stores.inbox.post(
            self.run.project_id,
            ORCHESTRATOR,
            key=f"{self.run.id}:{task.slide_id}:{task.round}:{task.stalls}:{task.report.status}",
            body=f"{task.slide_id} {task.report.status}: {task.report.reason}",
        )

    async def _ask(self, task: SlideTask, text: str, options: list[str] | None = None) -> None:
        question = Question(text=text, options=options or [], slide_id=task.slide_id)
        await self._stores.questions.ask(self.run.project_id, question)

    async def _finish(self) -> bool:
        """Commit the deck, but keep what was changed while the run wrote.

        Return False when a command gave more work meanwhile.
        """
        async with self._project_lock, self._command_lock:
            if any(self.run.turn(t) == "writer" for t in self.run.slides):
                return False
            await self._save_deck()
            self.run.status = "done"
            # Before the save: who sees the run done also sees that the orchestrator answers it.
            if await self._stores.inbox.pending(self.run.project_id, ORCHESTRATOR):
                self._wake(self.run.project_id)
            await self._stores.runs.save(self.run)
            return True

    async def _save_deck(self) -> None:
        plan = await self._repos.plan.get()
        current = await self._repos.deck.find()
        unmerged = [t for t in self.run.slides if t.made and not t.merged]
        if unmerged:
            theme = plan.effective_theme
            made = Deck(theme=theme, slides=[t.made.slide for t in unmerged if t.made])
            current = current or Deck(theme=theme, slides=[])
            self.run.kept = made.edited_in(current, self.run.base)
            deck = made.keeping(current, self.run.kept, [s.id for s in plan.slides])
            await self._repos.deck.commit(deck)
            for task in unmerged:
                task.merged = True
            for slide_id in self.run.kept:
                text = KEPT_QUESTION.format(slide_id=slide_id)
                question = Question(text=text, slide_id=slide_id)
                await self._stores.questions.ask(self.run.project_id, question)
            if self.run.theme not in (
                None,
                theme,
            ):  # the theme changed during the run: check every slide
                await self._recheck(deck)
        await self._repos.project.set_phase(await self._repos.deck.resting_phase())

    async def _recheck(self, deck: Deck) -> None:
        generator = DeckGenerator(
            self._repos.plan,
            self._repos.deck,
            self._repos.assets,
            self._repos.review,
            self._writer,
        )
        try:
            report = await generator.check(deck.slides, deck.theme)
        except ChromeFailedError as error:  # the deck is saved: the run did not fail
            found = [("deck", "unchecked", f"not checked in the new theme: {error}")]
        else:
            found = [
                (i.slide_id, i.code, f"in the new theme: {i.message}")
                for i in report.issues
                if i.severity == "error"
            ]
        for slide_id, code, message in found:
            await self._stores.inbox.post(
                self.run.project_id,
                ORCHESTRATOR,
                key=f"{self.run.id}:theme:{slide_id}:{code}",
                body=f"{slide_id} needs_orchestrator: {message}",
            )
