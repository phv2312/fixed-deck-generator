import asyncio
from collections.abc import Mapping

from agents import Agent, RunConfig, Runner
from agents.exceptions import AgentsException
from agents.items import TResponseInputItem

from decks.agents.deck.models import SlideBrief, WrittenSlide
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.checker import SlideChecker
from decks.agents.deck.services.critic import SlideCritic
from decks.agents.exceptions import SlideNotWrittenError
from decks.agents.usage import BudgetCheck, UsageMeter
from decks.slides.exceptions import ChromeFailedError, SlideParseError
from decks.slides.models import Issue, SlideHtml

WRITER_MAX_TURNS = 1  # one answer for each try
ERROR_DETAIL_CHARS = 120  # longest error text kept in a failure reason


class SlideWriter:
    """Ask the model for the HTML of one slide, check it, and ask again with the issues.

    The checks are the static rules, then the layout in Chrome, then the review of the picture.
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
    ) -> WrittenSlide:
        """Write the slide of ``brief``. ``images`` maps picture names to their data URIs."""
        async with self._gate:
            return await self._write(brief, meter, images, budget_check)

    async def _write(
        self,
        brief: SlideBrief,
        meter: UsageMeter,
        images: Mapping[str, str] | None,
        budget_check: BudgetCheck | None,
    ) -> WrittenSlide:
        messages: str | list[TResponseInputItem] = self._prompts.slide(brief)
        best: WrittenSlide | None = None
        cause = "no reply"
        attempt = 0
        for attempt in range(1, self._max_attempts + 1):
            if budget_check is not None:
                await budget_check()
            try:
                result = await Runner.run(
                    self._agent, messages, run_config=self._run_config, max_turns=WRITER_MAX_TURNS
                )
            except AgentsException as error:
                meter.add_failed(error)
                cause = f"{type(error).__name__}: {str(error).splitlines()[0][:ERROR_DETAIL_CHARS]}"
                continue
            meter.add(result.context_wrapper.usage)
            reply = str(result.final_output or "")
            try:
                slide = SlideHtml.parse(reply)
            except SlideParseError as error:
                issues = [Issue(code="root", message=str(error))]
                cause = str(error)
            else:
                issues = await self._check(slide, brief, meter, images, budget_check)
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

    async def _check(
        self,
        slide: SlideHtml,
        brief: SlideBrief,
        meter: UsageMeter,
        images: Mapping[str, str] | None,
        budget_check: BudgetCheck | None,
    ) -> list[Issue]:
        """Run the checks from cheap to costly. A step runs only when the earlier ones pass."""
        issues = brief.picture_issues(slide)
        try:
            issues += await self._checker.check(slide, brief.theme)
            if any(i.is_error for i in issues) or self._critic is None:
                return issues
            review = f"{brief.request}\n\n{brief.instruction}".strip()
            return issues + await self._critic.review(
                slide, brief.theme, review, meter=meter, images=images, budget_check=budget_check
            )
        except ChromeFailedError as error:
            # One failed browser run must not throw away the other slides of the deck.
            return [*issues, Issue(code="unchecked", message=str(error), severity="warning")]
