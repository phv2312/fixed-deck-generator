import asyncio
from collections.abc import Mapping
from typing import Self

from decks.agents.context import ProjectContext
from decks.agents.deck.models import (
    CheckReport,
    DeckReport,
    MadeSlide,
    SlideBrief,
    WrittenSlide,
)
from decks.agents.deck.services.images import SlideImages
from decks.agents.deck.services.placeholder import SlidePlaceholder
from decks.agents.deck.services.writer import SlideWriter
from decks.agents.events import EventSink
from decks.agents.exceptions import PlanIncompleteError, PlanNotApprovedError, SlideNotWrittenError
from decks.agents.models import DeckReady, PlanUpdated, SlideReady
from decks.agents.usage import BudgetCheck, UsageMeter
from decks.models.plan import Plan, PlannedSlide, PlannedSlideInput
from decks.models.slides import Deck, Slide
from decks.repos import DeckRepository, PlanRepository, ProjectRepository
from decks.repos.assets import AssetRepository
from decks.repos.exceptions import SlideNotFoundError


class DeckGenerator:
    """Make the deck of an approved plan: one slide for each plan slide, written in parallel."""

    def __init__(
        self,
        project: ProjectRepository,
        plan: PlanRepository,
        deck: DeckRepository,
        assets: AssetRepository,
        sink: EventSink,
        writer: SlideWriter,
        *,
        meter: UsageMeter | None = None,
        budget_check: BudgetCheck | None = None,
    ) -> None:
        self._project = project
        self._plan = plan
        self._deck = deck
        self._assets = assets
        self._sink = sink
        self._writer = writer
        self._images = SlideImages(assets)
        self._meter = meter or UsageMeter()
        self._budget_check = budget_check

    @classmethod
    def from_context(cls, ctx: ProjectContext) -> Self:
        return cls(
            ctx.repos.project,
            ctx.repos.plan,
            ctx.repos.deck,
            ctx.repos.assets,
            ctx.sink,
            ctx.writer,
            meter=ctx.meter,
            budget_check=ctx.ensure_budget,
        )

    async def generate(self, plan: Plan) -> DeckReport:
        """Write every slide of ``plan`` and save the deck, in phase ``generating`` meanwhile."""
        self.require_ready(plan)
        before = await self._project.phase()
        if before == "generating":  # a run that goes on after a restart
            before = "generated" if await self._deck.find() else "approved"
        await self._project.set_phase("generating")
        try:
            report = await self._generate(plan)
        except BaseException:
            await self._project.set_phase(before)
            raise
        await self._sink.emit(
            DeckReady(built=report.built, failed=report.failed, warnings=report.warnings)
        )
        return report

    async def rewrite(self, plan: Plan, slide_id: str, instruction: str) -> CheckReport:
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
        )
        written = await self.write(brief)
        slide = Slide(id=slide_id, html=written.html.text)
        await self._deck.commit(deck.with_slide(index, slide))
        return CheckReport.of(written.slide_issues(slide_id))

    async def add_slides(self, items: list[PlannedSlideInput], after_id: str | None) -> DeckReport:
        """Write new slides after ``after_id``, or at the end, and add them to the plan and deck.

        The other slides stay as they are. On a failure the plan is as it was; the deck is
        written last, so it is not changed.
        """
        before = await self._plan.get()
        self.require_ready(before)
        deck = await self._deck.get()
        position = deck.position_after(after_id)
        if position is None:
            raise SlideNotFoundError(str(after_id))
        new_ids = {draft.id for draft in before.drafts_from(items, added=True)}
        plan = await self._plan.add_slides(items, after_id=after_id, added=True)
        try:
            drafts = [s for s in plan.slides if s.id in new_ids]
            uploads = await self._assets.uploads()
            briefs = [SlideBrief.of(plan, draft, uploads) for draft in drafts]
            made = await self._make_all(drafts, briefs, len(plan.slides))
            slides = [m.slide for m in made]
            revision = await self._deck.commit(deck.with_slides_inserted(slides, position))
        except BaseException:
            await self._plan.save(before)
            raise
        report = DeckReport(
            built=sum(1 for m in made if not m.stood_in),
            failed=[m.slide.id for m in made if m.stood_in],
            issues=[i for m in made for i in m.issues],
            warnings=[w for m in made for w in m.warnings],
            revision=revision,
        )
        await self._sink.emit(PlanUpdated.of(plan))
        await self._sink.emit(
            DeckReady(built=report.built, failed=report.failed, warnings=report.warnings)
        )
        return report

    @staticmethod
    def require_ready(plan: Plan) -> None:
        if plan.missing:
            raise PlanIncompleteError(plan.missing)
        if not plan.approved:
            raise PlanNotApprovedError

    async def _generate(self, plan: Plan) -> DeckReport:
        deck = await self._deck.find()
        uploads = await self._assets.uploads()
        briefs = [SlideBrief.of(plan, draft, uploads) for draft in plan.slides]
        made = await self._make_all(plan.slides, briefs, len(plan.slides))
        new_deck = Deck(
            revision=deck.revision if deck else 0,
            theme=plan.effective_theme,
            slides=[m.slide for m in made],
        )
        revision = await self.save_deck(new_deck)
        await self._project.set_phase("generated")
        return DeckReport(
            built=sum(1 for m in made if not m.stood_in),
            failed=[m.slide.id for m in made if m.stood_in],
            issues=[i for m in made for i in m.issues],
            warnings=[w for m in made for w in m.warnings],
            revision=revision,
        )

    async def save_deck(self, deck: Deck) -> int:
        return await self._deck.commit(deck)

    async def _make_all(
        self, drafts: list[PlannedSlide], briefs: list[SlideBrief], total: int
    ) -> list[MadeSlide]:
        """Make the slides at once. When one fails for good, stop the others."""
        tasks = [
            asyncio.ensure_future(self.make_slide(draft, brief, total))
            for draft, brief in zip(drafts, briefs, strict=True)
        ]
        try:
            return list(await asyncio.gather(*tasks))
        except BaseException:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            raise

    async def make_slide(self, draft: PlannedSlide, brief: SlideBrief, total: int) -> MadeSlide:
        try:
            written = await self.write(brief)
        except SlideNotWrittenError as error:
            made = self.stand_in(draft, str(error))
        else:
            slide = Slide(id=draft.id, html=written.html.text)
            errors = len(written.errors)
            warnings = [f"slide {draft.id}: {errors} error(s) remain"] if errors else []
            made = MadeSlide(slide=slide, issues=written.slide_issues(draft.id), warnings=warnings)
        await self._sink.emit(
            SlideReady(
                index=brief.number,
                total=total,
                slide_id=draft.id,
                html=made.slide.html,
                stood_in=made.stood_in,
            )
        )
        return made

    async def write(
        self,
        brief: SlideBrief,
        *,
        meter: UsageMeter | None = None,
        budget_check: BudgetCheck | None = None,
    ) -> WrittenSlide:
        images: Mapping[str, str] = await self._images.uris(brief.picture_names)
        return await self._writer.write(
            brief,
            meter=meter or self._meter,
            images=images,
            budget_check=budget_check or self._budget_check,
        )

    @staticmethod
    def stand_in(draft: PlannedSlide, reason: str) -> MadeSlide:
        html = SlidePlaceholder.html(draft.title, draft.content.summary)
        return MadeSlide(
            slide=Slide(id=draft.id, html=html),
            warnings=[f"slide {draft.id}: a plain slide stands in. {reason}"],
            stood_in=True,
        )
