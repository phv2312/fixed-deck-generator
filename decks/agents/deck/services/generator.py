from collections.abc import Mapping
from contextlib import nullcontext
from typing import Self

from decks.agents.context import ProjectContext
from decks.agents.deck.models import CheckReport, MadeSlide, SlideBrief, WrittenSlide
from decks.agents.deck.services.images import SlideImages
from decks.agents.deck.services.placeholder import SlidePlaceholder
from decks.agents.deck.services.writer import ReviewStage, SlideWriter
from decks.agents.exceptions import PlanIncompleteError, PlanNotApprovedError
from decks.agents.models import SlideIssue
from decks.agents.usage import BudgetCheck, Heartbeat, UsageMeter
from decks.models.plan import Plan, PlannedSlide
from decks.models.slides import Slide
from decks.models.theme import ThemeName
from decks.repos import DeckRepository, PlanRepository
from decks.repos.assets import AssetRepository
from decks.repos.exceptions import SlideNotFoundError
from decks.repos.review import ReviewRepository
from decks.slides.models import SlideHtml


class DeckGenerator:
    """Write the slides of the deck of an approved plan, and check them."""

    def __init__(
        self,
        plan: PlanRepository,
        deck: DeckRepository,
        assets: AssetRepository,
        review: ReviewRepository,
        writer: SlideWriter,
        *,
        meter: UsageMeter | None = None,
        budget_check: BudgetCheck | None = None,
    ) -> None:
        self._plan = plan
        self._deck = deck
        self._assets = assets
        self._review = review
        self._writer = writer
        self._images = SlideImages(assets)
        self._meter = meter or UsageMeter()
        self._budget_check = budget_check

    @classmethod
    def from_context(cls, ctx: ProjectContext) -> Self:
        return cls(
            ctx.repos.plan,
            ctx.repos.deck,
            ctx.repos.assets,
            ctx.repos.review,
            ctx.writer,
            meter=ctx.meter,
            budget_check=ctx.ensure_budget,
        )

    async def rewrite(
        self, plan: Plan, slide_id: str, instruction: str, *, directives: list[str] | None = None
    ) -> CheckReport:
        """Write one slide again with the instruction. Return the issues that remain."""
        self.require_ready(plan)
        deck = await self._deck.get()
        draft = plan.slide(slide_id)
        index = deck.index_of(slide_id)
        if draft is None or index is None:
            raise SlideNotFoundError(slide_id)
        brief = SlideBrief.of(
            plan,
            draft,
            await self._assets.uploads(),
            instruction=instruction,
            current_html=deck.slides[index].html,
            directives=directives,
        )
        written = await self.write(brief)
        slide = Slide(id=slide_id, html=written.html.text)
        await self._deck.commit(deck.with_slide(index, slide))
        return CheckReport.of(written.slide_issues(slide_id))

    async def set_theme(self, theme: ThemeName) -> CheckReport:
        """Set the theme of the plan and the deck, and check every slide in it."""
        plan = await self._plan.commit((await self._plan.get()).add_meta("theme", theme))
        deck = await self._deck.find()
        if deck is None:
            return CheckReport.of([])
        await self._deck.commit(deck.model_copy(update={"theme": plan.effective_theme}))
        return await self.check(deck.slides, plan.effective_theme)

    async def check(self, slides: list[Slide], theme: ThemeName) -> CheckReport:
        """The layout problems of ``slides``."""
        sections = [SlideHtml(text=s.html) for s in slides]
        checks = await self._writer.checker.check_all(sections, theme)
        return CheckReport.of(
            [SlideIssue.of(s.id, i) for s, found in zip(slides, checks, strict=True) for i in found]
        )

    @staticmethod
    def require_ready(plan: Plan) -> None:
        if plan.missing:
            raise PlanIncompleteError(plan.missing)
        if not plan.approved:
            raise PlanNotApprovedError

    async def write(
        self,
        brief: SlideBrief,
        *,
        beat: Heartbeat = lambda: None,
        reviewing: ReviewStage = nullcontext,
    ) -> WrittenSlide:
        """Write the slide of ``brief``, and keep the verdict on it."""
        images: Mapping[str, str] = await self._images.uris(brief.picture_names)
        written = await self._writer.write(
            brief,
            meter=self._meter,
            images=images,
            budget_check=self._budget_check,
            beat=beat,
            reviewing=reviewing,
        )
        if written.verdict is not None:
            await self._review.record(written.verdict)
        return written

    @staticmethod
    def stand_in(draft: PlannedSlide) -> MadeSlide:
        html = SlidePlaceholder.html(draft.title, draft.content.summary)
        return MadeSlide(slide=Slide(id=draft.id, html=html))
