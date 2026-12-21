import asyncio
from collections.abc import Mapping

from agents import Agent, RunConfig, Runner
from agents.exceptions import AgentsException
from agents.items import TResponseInputItem
from pydantic import ValidationError

from decks.agents.deck.models import Report, SlideBrief, WrittenSlide
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.checker import SlideChecker
from decks.agents.deck.services.critic import SlideCritic
from decks.agents.exceptions import SlideNotWrittenError, SlideReportedError
from decks.agents.tool_errors import validation_text
from decks.agents.usage import BudgetCheck, Heartbeat, UsageMeter
from decks.slides.exceptions import ChromeFailedError, SlideParseError
from decks.slides.models import Issue, SlideHtml

WRITER_MAX_TURNS = 1  # one answer for each try
ERROR_DETAIL_CHARS = 120  # longest error text kept in a failure reason


class SlideWriter:
    """Ask the model for the HTML of one slide, check it, and ask again with the issues.

    The checks are the layout in Chrome, then the review of the picture.
    A step runs only when the earlier ones found no error. When the tries end, the try with the
    fewest errors is kept and its issues stay in the result. A gate limits how many slides the
    writer makes at once, across all callers.
    """

    def __init__(
        self,
        agent: Agent[None],
        prompts: DeckPrompts,
        checker: SlideChecker,
        critic: SlideCritic | None,
        run_config: RunConfig,
        *,
        max_attempts: int,
        concurrency: int,
    ) -> None:
        self._agent = agent
        self._prompts = prompts
        self._checker = checker
        self._critic = critic
        self._run_config = run_config
        self._max_attempts = max_attempts
        self._gate = asyncio.Semaphore(concurrency)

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
    ) -> WrittenSlide:
        """Write the slide of ``brief``. ``images`` maps picture names to their data URIs.

        ``beat`` is called around each model call and each render. Raise ``SlideReportedError``
        when the writer answers with a report instead of a slide.
        """
        async with self._gate:
            return await self._write(brief, meter, images, budget_check, beat)

    async def _write(
        self,
        brief: SlideBrief,
        meter: UsageMeter,
        images: Mapping[str, str] | None,
        budget_check: BudgetCheck | None,
        beat: Heartbeat,
    ) -> WrittenSlide:
        messages: str | list[TResponseInputItem] = self._prompts.slide(brief)
        best: WrittenSlide | None = None
        cause = "no reply"
        attempt = 0
        for attempt in range(1, self._max_attempts + 1):
            if budget_check is not None:
                await budget_check()
            beat()
            try:
                result = await Runner.run(
                    self._agent, messages, run_config=self._run_config, max_turns=WRITER_MAX_TURNS
                )
            except AgentsException as error:
                meter.add_failed(error)
                cause = f"{type(error).__name__}: {str(error).splitlines()[0][:ERROR_DETAIL_CHARS]}"
                continue
            meter.add(result.context_wrapper.usage)
            beat()
            reply = str(result.final_output or "")
            try:
                self._raise_report(brief.slide_id, reply)
                slide = SlideHtml.parse(reply)
            except ValidationError as error:
                issues = [Issue(code="report", message=validation_text(error))]
                cause = issues[0].message
            except SlideParseError as error:
                issues = [Issue(code="root", message=str(error))]
                cause = str(error)
            else:
                issues = await self._check(slide, brief, meter, images, budget_check, beat)
                candidate = WrittenSlide(html=slide, issues=issues, attempts=attempt)
                if best is None or len(candidate.errors) < len(best.errors):
                    best = candidate
            if not any(i.is_error for i in issues):
                break
            retry: TResponseInputItem = {"role": "user", "content": self._prompts.retry(issues)}
            messages = [*result.to_input_list(), retry]
        if best is None:
            raise SlideNotWrittenError(brief.slide_id, cause)
        return best.model_copy(update={"attempts": attempt})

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
    ) -> list[Issue]:
        """Run the checks from cheap to costly. A step runs only when the earlier ones pass."""
        issues = brief.picture_issues(slide)
        try:
            issues += await self._checker.check(slide, brief.theme)
            beat()
            if any(i.is_error for i in issues) or self._critic is None:
                return issues
            review = f"{brief.request}\n\n{brief.instruction}".strip()
            seen = await self._critic.review(
                slide, brief.theme, review, meter=meter, images=images, budget_check=budget_check
            )
            beat()
            return issues + seen
        except ChromeFailedError as error:
            # One failed browser run must not throw away the other slides of the deck.
            return [*issues, Issue(code="unchecked", message=str(error), severity="warning")]
