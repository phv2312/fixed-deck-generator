import asyncio
from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager, nullcontext

import structlog
from agents import Agent
from agents.items import TResponseInputItem
from pydantic import ValidationError

from decks import limits
from decks.agents.deck.models import Report, Review, SlideBrief, WrittenSlide
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.checker import SlideChecker
from decks.agents.deck.services.decision import DecisionModel
from decks.agents.deck.services.reviewer import ReviewSession, SlideReviewer
from decks.agents.deck.services.routing import Deployments, Route
from decks.agents.deck.services.warmup import PromptCacheWarmup
from decks.agents.engine import AgentEngine
from decks.agents.exceptions import (
    ModelRunError,
    SlideNotWrittenError,
    SlideReportedError,
)
from decks.agents.tool_errors import validation_text
from decks.agents.usage import BudgetCheck, Heartbeat, UsageMeter
from decks.slides.exceptions import ChromeFailedError, SlideParseError
from decks.slides.models import Issue, SlideHtml

logger = structlog.get_logger()

NOT_A_SLIDE = (
    "A writer had to answer with the HTML of a slide. Is the text a refusal or a question "
    "(refusal), or a slide that is badly formed (broken)?"
)
NOT_A_SLIDE_ANSWERS = ("refusal", "broken")

# Entered while the reviewer looks at a try.
type ReviewStage = Callable[[], AbstractAsyncContextManager[None]]


class SlideWriter:
    """Ask the model for the HTML of one slide, check it, and ask again with the issues.

    The checks are the layout in Chrome, then the review of the slide.
    A step runs only when the earlier ones found no error. When the tries end, the try with the
    fewest errors is kept and its issues stay in the result. A gate limits how many slides the
    writer makes at once, across all callers.
    """

    def __init__(
        self,
        agent: Agent[None],
        prompts: DeckPrompts,
        checker: SlideChecker,
        reviewer: SlideReviewer | None,
        engine: AgentEngine,
        *,
        max_attempts: int,
        concurrency: int,
        deployments: Deployments | None = None,
        engines: Mapping[str, AgentEngine] | None = None,
        decisions: DecisionModel | None = None,
    ) -> None:
        self._agent = agent
        self._prompts = prompts
        self._checker = checker
        self._reviewer = reviewer
        self._engine = engine
        self._max_attempts = max_attempts
        self._gate = asyncio.Semaphore(concurrency)
        self._warmup = PromptCacheWarmup()
        self._deployments = deployments or Deployments(normal="default")
        self._engines = engines or {}  # of the deployments that are not ``normal``
        self._decisions = decisions

    def route(self, brief: SlideBrief, *, escalations: int = 0) -> Route:
        return Route.of(brief.slide_type, self._deployments, escalations=escalations)

    @property
    def checker(self) -> SlideChecker:
        return self._checker

    async def write(
        self,
        brief: SlideBrief,
        *,
        meter: UsageMeter,
        images: Mapping[str, str] | None = None,
        budget_check: BudgetCheck | None = None,
        beat: Heartbeat = lambda: None,
        reviewing: ReviewStage = nullcontext,
    ) -> WrittenSlide:
        """Write the slide of ``brief``. ``images`` maps picture names to their data URIs.

        ``beat`` is called around each model call and each render, and ``reviewing`` around each
        review. Raise ``SlideReportedError``
        when the writer answers with a report instead of a slide.
        """
        async with self._gate:
            return await self._write(brief, meter, images, budget_check, beat, reviewing)

    async def _write(
        self,
        brief: SlideBrief,
        meter: UsageMeter,
        images: Mapping[str, str] | None,
        budget_check: BudgetCheck | None,
        beat: Heartbeat,
        reviewing: ReviewStage,
    ) -> WrittenSlide:
        session = ReviewSession()  # one for all tries, so the later reviews get only the changes
        prompt = self._prompts.slide(brief)
        messages: str | list[TResponseInputItem] = prompt
        spoke, reply = "", ""  # the deployment and the text of the last reply
        best: WrittenSlide | None = None
        cause = "no reply"
        attempt = 0
        for attempt in range(1, self._max_attempts + 1):
            if budget_check is not None:
                await budget_check()
            route = self.route(brief, escalations=attempt - 1)
            logger.info("writer_routed", slide_id=brief.slide_id, reason=route.reason)
            if isinstance(messages, list) and route.deployment != spoke:
                messages = self._carried(prompt, reply, messages[-1])
            engine = self._engines.get(route.deployment, self._engine)
            try:
                async with self._warmup.call(route.deployment, engine.prompt_cache_seconds):
                    beat()  # after the wait, so that a long wait is not taken for a silent call
                    answer = await engine.ask(self._agent, messages)
            except ModelRunError as error:
                meter.add_failed(error)
                detail = error.detail.splitlines()[0][: limits.ERROR_DETAIL_CHARS.value]
                cause = f"{error.kind}: {detail}"
                continue
            meter.add(answer.usage)
            beat()
            spoke, reply = route.deployment, str(answer.output or "")
            try:
                self._raise_report(brief.slide_id, reply)
                slide = SlideHtml.parse(reply)
            except ValidationError as error:
                issues = [Issue(code="report", message=validation_text(error))]
                cause = issues[0].message
            except SlideParseError as error:
                issues = [Issue(code="root", message=str(error))]
                cause = str(error)
                if best is None:
                    await self._raise_refusal(brief.slide_id, reply, meter, budget_check, beat)
            else:
                issues, review = await self._check(
                    slide, brief, meter, images, budget_check, beat, session, reviewing
                )
                candidate = WrittenSlide(
                    html=slide,
                    issues=issues,
                    review=review,
                    attempts=attempt,
                    route=route.reason,
                )
                if best is None or len(candidate.errors) < len(best.errors):
                    best = candidate
            if not any(i.is_error for i in issues):
                break
            retry: TResponseInputItem = {"role": "user", "content": self._prompts.retry(issues)}
            messages = [*answer.history, retry]
        if best is None:
            raise SlideNotWrittenError(brief.slide_id, cause)
        return best.model_copy(update={"attempts": attempt})

    @staticmethod
    def _carried(prompt: str, reply: str, retry: TResponseInputItem) -> list[TResponseInputItem]:
        """The conversation for another deployment: the texts, without the items of the first."""
        return [{"role": "user", "content": prompt}, {"role": "assistant", "content": reply}, retry]

    async def _raise_refusal(
        self,
        slide_id: str,
        reply: str,
        meter: UsageMeter,
        budget_check: BudgetCheck | None,
        beat: Heartbeat,
    ) -> None:
        """Stop the tries when the writer refused in words instead of with a report.

        Code cannot tell such a reply from a broken slide, so the decision model does. When it
        does not know, the writer is asked again.
        """
        if self._decisions is None or not reply.strip() or "<section" in reply.lower():
            return
        if budget_check is not None:
            await budget_check()
        beat()
        answer = await self._decisions.decide(NOT_A_SLIDE, NOT_A_SLIDE_ANSWERS, reply, meter=meter)
        beat()
        if answer == "refusal":
            said = " ".join(reply.split())[: limits.ERROR_DETAIL_CHARS.value]
            reason = f"the writer answered with words, not a slide: {said}"
            raise SlideReportedError(slide_id, reason, "needs_orchestrator", [])

    @staticmethod
    def _raise_report(slide_id: str, reply: str) -> None:
        report = Report.of_reply(reply)
        if report is not None and report.status != "finished":
            raise SlideReportedError(slide_id, report.reason, report.status, report.slide_ids)

    async def _check(
        self,
        slide: SlideHtml,
        brief: SlideBrief,
        meter: UsageMeter,
        images: Mapping[str, str] | None,
        budget_check: BudgetCheck | None,
        beat: Heartbeat,
        session: ReviewSession,
        reviewing: ReviewStage,
    ) -> tuple[list[Issue], Review | None]:
        """Run the checks from cheap to costly. A step runs only when the earlier ones pass."""
        issues = brief.picture_issues(slide)
        try:
            issues += await self._checker.check(slide, brief.theme)
            beat()
            if any(i.is_error for i in issues) or self._reviewer is None:
                return issues, None
            async with reviewing():
                review = await self._reviewer.review(
                    slide,
                    brief.theme,
                    brief.review_text,
                    meter=meter,
                    session=session,
                    images=images,
                    budget_check=budget_check,
                )
            beat()
        except ChromeFailedError as error:
            # One failed browser run must not throw away the other slides of the deck.
            return [*issues, Issue(code="unchecked", message=str(error), severity="warning")], None
        # Only a `fix` goes back to the writer: the user answers an `ask`, a `note` just stays.
        found = review.findings if review else []
        issues += [
            Issue(code="visual", message=f"{f.where}: {f.problem}. Fix: {f.fix}".strip())
            for f in found
            if f.kind == "fix"
        ]
        return issues, review
