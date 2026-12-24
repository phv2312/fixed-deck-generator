import structlog
from pydantic import ValidationError
from pydantic_ai import ModelRetry, RunContext

from decks.agents.context import ProjectContext
from decks.agents.deck.models import SlideBrief
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.images import SlideImages
from decks.agents.deck.services.reviewer import SlideReviewer
from decks.agents.usage import UsageMeter
from decks.models.plan import Plan
from decks.models.slides import Deck, Slide
from decks.repos import Repos
from decks.slides.exceptions import ChromeFailedError, SlideParseError
from decks.slides.models import Issue, SlideHtml

logger = structlog.get_logger()


class SlideWriting:
    """What the writer does with a slide: read its brief, check it, and save it into the deck."""

    def __init__(self, reviewer: SlideReviewer | None, prompts: DeckPrompts) -> None:
        self._reviewer = reviewer
        self._prompts = prompts

    async def read_brief(self, ctx: RunContext[ProjectContext], slide_id: str) -> str:
        """What the slide ``slide_id`` of the plan must show, and its HTML when it has some."""
        repos = ctx.deps.repos
        plan = await repos.plan.get()
        deck = await repos.deck.find()
        current = deck.slide(slide_id) if deck else None
        brief = await self._brief(repos, plan, slide_id, current.html if current else "")
        return self._prompts.slide(brief)

    async def save_slide(self, ctx: RunContext[ProjectContext], slide_id: str, html: str) -> str:
        """Check the HTML of the slide and put it into the deck."""
        repos = ctx.deps.repos
        plan = await repos.plan.get()
        brief = await self._brief(repos, plan, slide_id)
        try:
            slide = SlideHtml.parse(html)
        except (SlideParseError, ValidationError) as error:
            raise ModelRetry(str(error)) from error
        issues = brief.picture_issues(slide) + await self._check(ctx, slide, brief)
        # The last try is kept with its problems: a slide with a flaw beats no slide.
        if issues and ctx.retry < ctx.max_retries:
            raise ModelRetry(self._prompts.retry(issues))
        theme = plan.effective_theme
        async with repos.deck.lock:
            plan = await repos.plan.get()
            deck = await repos.deck.find() or Deck(theme=theme, slides=[])
            slides = {s.id: s for s in deck.slides}
            slides[slide_id] = Slide(id=slide_id, html=slide.text)
            ordered = [slides[s.id] for s in plan.slides if s.id in slides]
            await repos.deck.commit(deck.model_copy(update={"theme": theme, "slides": ordered}))
        left = "; ".join(i.message for i in issues)
        return f"saved {slide_id}" + (f", with problems left: {left}" if left else "")

    async def _brief(
        self, repos: Repos, plan: Plan, slide_id: str, current_html: str = ""
    ) -> SlideBrief:
        planned = plan.slide(slide_id)
        if planned is None:
            ids = ", ".join(s.id for s in plan.slides)
            message = f"no slide {slide_id}. The plan has: {ids}"
            raise ModelRetry(message)
        return SlideBrief.of(
            plan,
            planned,
            await repos.assets.uploads(),
            current_html=current_html,
            directives=(await repos.memory.get()).directives,
        )

    async def _check(
        self, ctx: RunContext[ProjectContext], slide: SlideHtml, brief: SlideBrief
    ) -> list[Issue]:
        """The layout first, then the reviewer when the layout has no error."""
        repos = ctx.deps.repos
        try:
            issues = (await ctx.deps.checker.measure([slide], brief.theme))[0]
            if issues or self._reviewer is None:
                return issues
            meter = UsageMeter()  # a writer ends after its turn, so it stores its own tokens
            review = await self._reviewer.review(
                slide,
                brief.theme,
                brief.review_text,
                meter=meter,
                images=await SlideImages(repos.assets).uris(brief.picture_names),
            )
            await repos.usage.record(meter.total)
        except ChromeFailedError as error:
            logger.warning("slide_unchecked", error=str(error))
            return []
        found = review.findings if review else []
        return issues + [
            Issue(code="visual", message=f"{f.where}: {f.problem}. Fix: {f.fix}") for f in found
        ]
