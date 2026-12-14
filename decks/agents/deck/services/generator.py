import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Self

from agents import Agent, AgentOutputSchema, RunConfig, Runner
from agents.exceptions import AgentsException
from pydantic import ValidationError

from decks.agents.catalog import FALLBACK_KIND, SlideCatalog
from decks.agents.context import ProjectContext
from decks.agents.deck.models import DeckReport
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.fallback import SlideFallback
from decks.agents.deck.services.fitter import LayoutFitter
from decks.agents.events import EventSink
from decks.agents.exceptions import (
    FillFailedError,
    PlanIncompleteError,
    PlanNotApprovedError,
)
from decks.agents.models import DeckProgress, DeckReady, LayoutIssue
from decks.agents.services.checker import DeckChecker
from decks.agents.usage import UsageMeter
from decks.models.elements import Image
from decks.models.plan import Plan, PlannedSlide
from decks.models.slides import Deck, Slide
from decks.repos import DeckRepository, ProjectRepository
from decks.repos.assets import ASSET_DIR, AssetRepository
from decks.repos.exceptions import SlideNotFoundError
from decks.visuals.service import VisualService

if TYPE_CHECKING:
    pass

DEFAULT_CONCURRENCY = 4  # slides filled in parallel
MAX_FILL_ATTEMPTS = 2  # first try plus one retry with the error as feedback
ERROR_DETAIL_CHARS = 120  # longest error text kept in a warning
FILL_MAX_TURNS = 1  # the filler agent answers in one turn


@dataclass
class FilledSlide:
    draft: PlannedSlide
    slide: Slide | None
    warnings: list[str] = field(default_factory=list)


class DeckGenerator:
    def __init__(
        self,
        project: ProjectRepository,
        deck: DeckRepository,
        sink: EventSink,
        catalog: SlideCatalog,
        *,
        run_config: RunConfig | None = None,
        concurrency: int = DEFAULT_CONCURRENCY,
        visuals: VisualService | None = None,
        meter: UsageMeter | None = None,
        budget_check: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        self._project = project
        self._deck = deck
        self._sink = sink
        self._catalog = catalog
        self._checker = DeckChecker()
        self._run_config = run_config or RunConfig()
        self._concurrency = concurrency
        self._visuals = visuals
        self._meter = meter or UsageMeter()
        self._budget_check = budget_check
        self._fallbacks = SlideFallback(catalog)
        self._fitter = LayoutFitter()

    @classmethod
    def from_context(cls, ctx: ProjectContext) -> Self:
        return cls(
            ctx.repos.project,
            ctx.repos.deck,
            ctx.sink,
            ctx.catalog,
            run_config=ctx.run_config,
            visuals=ctx.visuals,
            meter=ctx.meter,
            budget_check=ctx.ensure_budget,
        )

    async def generate(self, plan: Plan) -> DeckReport:
        self._require_ready(plan)
        before = await self._project.phase()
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

    async def fix_slide(self, plan: Plan, slide_id: str, instructions: str) -> list[LayoutIssue]:
        """Rebuild one slide with the instructions. Return the layout issues that remain."""
        self._require_ready(plan)
        deck = await self._deck.get()
        draft = plan.slide(slide_id)
        index = deck.index_of(slide_id)
        if draft is None or index is None:
            raise SlideNotFoundError(slide_id)
        filled = await self._fill(draft, plan, instructions)
        if filled.slide is None:
            raise FillFailedError(draft.kind or FALLBACK_KIND, slide_id, "no slide built")
        slide = filled.slide.numbered(index + 1)
        await self._deck.commit(deck.with_slide(index, slide))
        return self._checker.check_slide(slide, draft)

    def _require_ready(self, plan: Plan) -> None:
        if plan.missing:
            raise PlanIncompleteError(plan.missing)
        if not plan.approved:
            raise PlanNotApprovedError

    async def _generate(self, plan: Plan) -> DeckReport:
        deck = await self._deck.find()
        asset_warnings = await self._visuals.sync(plan.effective_theme) if self._visuals else []
        results = await self._fill_all(plan)
        slides = [r.slide for r in results if r.slide is not None]
        new_deck = Deck.from_plan(plan, slides, deck.revision if deck else 0)
        revision = await self._deck.commit(new_deck)
        await self._project.set_phase("generated")
        issues = self._checker.check_deck(new_deck, plan)
        failed = [r.draft.id for r in results if r.slide is None]
        warnings = asset_warnings + [w for r in results for w in r.warnings]
        return DeckReport(
            built=len(slides), failed=failed, issues=issues, warnings=warnings, revision=revision
        )

    def _valid(self, kind: str | None) -> str:
        kind = self._catalog.resolve(kind)
        return kind if kind is not None and kind in self._catalog else FALLBACK_KIND

    async def _fill_all(self, plan: Plan) -> list[FilledSlide]:
        gate = asyncio.Semaphore(self._concurrency)

        async def one(index: int, draft: PlannedSlide) -> FilledSlide:
            async with gate:
                filled = await self._fill(draft, plan, "")
            await self._sink.emit(
                DeckProgress(
                    index=index, total=len(plan.slides), slide_id=draft.id, kind=draft.kind or ""
                )
            )
            return filled

        return list(await asyncio.gather(*(one(i, d) for i, d in enumerate(plan.slides, 1))))

    async def _has_broken_asset(self, draft: PlannedSlide) -> bool:
        image = draft.content.image
        if image is None or not image.startswith(f"{ASSET_DIR}/"):
            return False
        return self._visuals is None or (not await self._visuals.usable(image))

    async def _fill(self, draft: PlannedSlide, plan: Plan, feedback: str) -> FilledSlide:
        kind = self._valid(draft.kind)

        # Image exists but is broken
        if await self._has_broken_asset(draft):
            imageless = draft.content.model_copy(update={"image": None})
            fallback = self._fallback(draft.model_copy(update={"content": imageless}))
            note = f"slide {draft.id}: asset {draft.content.image} is missing"
            return FilledSlide(draft, fallback.slide, [note, *fallback.warnings])

        # SlideSpec requires image but plan has none
        if "image" in self._catalog.required_fields(kind) and not draft.content.image:
            fallback = self._fallback(draft)
            note = f"slide {draft.id}: kind {kind} needs an image and the plan has none"
            return FilledSlide(draft, fallback.slide, [note, *fallback.warnings])

        cause = ""
        for _ in range(MAX_FILL_ATTEMPTS):
            try:
                slide = self._fitter.fit(await self._build(draft, plan, kind, feedback))
            except (AgentsException, ValidationError, ValueError) as exc:
                cause = (
                    f"{kind}: {type(exc).__name__}: {str(exc).splitlines()[0][:ERROR_DETAIL_CHARS]}"
                )
                feedback = f"The previous attempt failed: {exc}"
                continue
            image = draft.content.image
            if image and self._lost_picture(slide, kind, image):
                cause = f"{kind}: the picture {image} is not on the slide"
                feedback = f"Set the image field to exactly {image}."
                continue
            errors = [i for i in self._checker.check_slide(slide, draft) if i.severity == "error"]
            if not errors:
                return FilledSlide(draft, slide, self._picture_warnings(draft, kind))
            cause = f"{kind}: " + ", ".join(f"{i.code} {i.element_id} {i.message}" for i in errors)
            feedback = self._feedback(errors)
        return self._fallback(draft, cause)

    def _lost_picture(self, slide: Slide, kind: str, image: str) -> bool:
        if not AssetRepository.is_asset_path(image) or not self._catalog.shows_picture(kind):
            return False
        return not any(isinstance(e, Image) and e.src == image for e in slide.flat)

    def _picture_warnings(self, draft: PlannedSlide, kind: str) -> list[str]:
        if not draft.content.image or self._catalog.shows_picture(kind):
            return []
        return [f"slide {draft.id}: kind {kind} cannot show the picture {draft.content.image}"]

    def _feedback(self, issues: list[LayoutIssue]) -> str:
        return "Fix these layout problems: " + "; ".join(
            f"{i.message} ({i.suggestion})" for i in issues
        )

    async def _build(self, draft: PlannedSlide, plan: Plan, kind: str, feedback: str) -> Slide:
        builder = self._catalog.builder(kind)
        agent = Agent(
            name=f"fill-{kind}",
            instructions=DeckPrompts().fill,
            output_type=AgentOutputSchema(
                builder.SPEC, strict_json_schema=self._catalog.strict(kind)
            ),
        )
        if self._budget_check is not None:
            await self._budget_check()  # each slide is a model call: stop the build at the budget
        try:
            result = await Runner.run(
                agent,
                self._fill_prompt(draft, plan, kind, feedback),
                max_turns=FILL_MAX_TURNS,
                run_config=self._run_config,
                session=None,
            )
        except AgentsException as error:
            self._meter.add_failed(error)
            raise
        self._meter.add(result.context_wrapper.usage)
        spec = builder.SPEC.model_validate(result.final_output)
        slide = Slide(
            id=draft.id,
            family=self._catalog.family_of(kind),
            kind=kind,
            elements=builder.build(spec),
        )
        return slide

    def _fill_prompt(self, draft: PlannedSlide, plan: Plan, kind: str, feedback: str) -> str:
        outline = "\n".join(f"{i}. {s.title}" for i, s in enumerate(plan.slides, 1))
        parts = [
            f"Deck audience: {plan.meta.get('audience', '')}",
            f"Deck outline:\n{outline}",
            f"Slide kind: {kind}",
            f"Slide title: {draft.title}",
            f"Slide purpose: {draft.purpose}",
            f"Slide content (JSON): {draft.content.model_dump_json(exclude_defaults=True)}",
        ]
        if feedback:
            parts.append(f"Change request: {feedback}")
        return "\n\n".join(parts)

    def _fallback(self, draft: PlannedSlide, cause: str = "") -> FilledSlide:
        result = self._fallbacks.build(draft, cause=cause)
        return FilledSlide(draft, result.slide, result.warnings)
