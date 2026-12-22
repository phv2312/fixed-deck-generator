from collections.abc import Mapping
from contextlib import nullcontext
from typing import Self

from decks.agents.context import ProjectContext
from decks.agents.deck.models import SlideBrief, WrittenSlide
from decks.agents.deck.services.images import SlideImages
from decks.agents.deck.services.placeholder import SlidePlaceholder
from decks.agents.deck.services.writer import ReviewStage, SlideWriter
from decks.agents.exceptions import PlanIncompleteError, PlanNotApprovedError
from decks.agents.usage import BudgetCheck, Heartbeat, UsageMeter
from decks.models.plan import Plan, PlannedSlide
from decks.models.slides import Slide
from decks.repos import Repos
from decks.repos.exceptions import SlideNotFoundError


class DeckGenerator:
    """Write the slides of the deck of an approved plan."""

    def __init__(
        self,
        repos: Repos,
        writer: SlideWriter,
        *,
        meter: UsageMeter | None = None,
        budget_check: BudgetCheck | None = None,
    ) -> None:
        self._plan = repos.plan
        self._deck = repos.deck
        self._assets = repos.assets
        self._writer = writer
        self._images = SlideImages(repos.assets)
        self._meter = meter or UsageMeter()
        self._budget_check = budget_check

    @classmethod
    def from_context(cls, ctx: ProjectContext, writer: SlideWriter) -> Self:
        return cls(ctx.repos, writer, meter=ctx.meter, budget_check=ctx.ensure_budget)

    async def rewrite(
        self, plan: Plan, slide_id: str, instruction: str, *, directives: list[str] | None = None
    ) -> WrittenSlide:
        """Write one slide again with the instruction, and store it."""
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
        return written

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
        """Write the slide of ``brief``. Nothing is stored."""
        images: Mapping[str, str] = await self._images.uris(brief.picture_names)
        return await self._writer.write(
            brief,
            meter=self._meter,
            images=images,
            budget_check=self._budget_check,
            beat=beat,
            reviewing=reviewing,
        )

    @staticmethod
    def stand_in(draft: PlannedSlide) -> Slide:
        html = SlidePlaceholder.html(draft.title, draft.content.summary)
        return Slide(id=draft.id, html=html)
