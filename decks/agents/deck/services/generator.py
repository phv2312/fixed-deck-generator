import asyncio
from dataclasses import dataclass, field
from functools import cached_property

from agents import Agent, AgentOutputSchema, RunConfig, Runner
from agents.exceptions import AgentsException
from pydantic import ValidationError

from decks.agents.catalog import FALLBACK_KIND, SlideCatalog
from decks.agents.deck.models import DeckReport, FixResult
from decks.agents.deck.prompts import DeckPrompts
from decks.agents.deck.services.fallback import SlideFallback
from decks.agents.deck.services.fitter import LayoutFitter
from decks.agents.events import EventSink
from decks.agents.exceptions import (
    FillFailedError,
    PlanIncompleteError,
    PlanMissingError,
    PlanNotApprovedError,
    RepairBudgetExceededError,
    SlideNotFoundError,
)
from decks.agents.models import DeckProgress, DeckReady, LayoutIssue
from decks.agents.services.checker import DeckChecker
from decks.agents.services.revisions import DeckRevisions
from decks.models.build import MAX_REPAIRS, BuildState, BuiltSlide
from decks.models.elements import Image
from decks.models.plan import Plan, SlideDraft
from decks.models.slides import Deck, Slide
from decks.models.theme import FONT, THEMES
from decks.repos import Repos
from decks.repos.assets import ASSET_DIR, AssetRepository
from decks.visuals.service import VisualService

DEFAULT_CONCURRENCY = 4  # slides filled in parallel
MAX_FILL_ATTEMPTS = 2  # first try plus one retry with the error as feedback
ERROR_DETAIL_CHARS = 120  # longest error text kept in a warning
FILL_MAX_TURNS = 1  # the filler agent answers in one turn


@dataclass
class FilledSlide:
    draft: SlideDraft
    slide: Slide | None
    warnings: list[str] = field(default_factory=list)


class DeckGenerator:
    def __init__(
        self,
        repos: Repos,
        sink: EventSink,
        catalog: SlideCatalog,
        checker: DeckChecker,
        *,
        fallbacks: SlideFallback,
        fitter: LayoutFitter,
        run_config: RunConfig | None = None,
        concurrency: int = DEFAULT_CONCURRENCY,
        visuals: VisualService | None = None,
    ) -> None:
        self._repos = repos
        self._sink = sink
        self._catalog = catalog
        self._checker = checker
        self._run_config = run_config or RunConfig()
        self._concurrency = concurrency
        self._visuals = visuals
        self._fallbacks = fallbacks
        self._fitter = fitter

    @cached_property
    def _revisions(self) -> DeckRevisions:
        return DeckRevisions(self._repos.deck, self._repos.project)

    async def generate(self) -> DeckReport:
        plan = await self._precondition()
        before = await self._repos.project.load_state()
        await self._repos.project.save_state(
            before.model_copy(update={"phase": "generating", "repairs_remaining": MAX_REPAIRS})
        )
        try:
            report = await self._generate(plan)
        except BaseException:
            await self._repos.project.save_state(before)
            raise
        await self._sink.emit(
            DeckReady(built=report.built, failed=report.failed, warnings=report.warnings)
        )
        return report

    async def fix_slide(self, slide_id: str, instructions: str) -> FixResult:
        plan = await self._precondition()
        deck = await self._repos.deck.get()
        draft = plan.slide(slide_id)
        index = next((i for i, s in enumerate(deck.slides) if s.id == slide_id), None)
        if draft is None or index is None:
            raise SlideNotFoundError(slide_id)
        state = await self._repos.project.load_state()
        if state.repairs_remaining <= 0:
            raise RepairBudgetExceededError(self._repos.project_id)
        filled = await self._fill(draft, plan, instructions)
        if filled.slide is None:
            raise FillFailedError(draft.kind or FALLBACK_KIND, slide_id, "no slide built")
        slide = filled.slide.numbered(index + 1)
        built = {
            **state.built,
            slide_id: BuiltSlide(
                content_hash=draft.content_hash,
                revision=deck.revision + 1,
                warnings=filled.warnings,
            ),
        }
        left = state.repairs_remaining - 1
        await self._revisions.commit(
            deck.with_slide(index, slide),
            state.model_copy(update={"built": built, "repairs_remaining": left}),
        )
        return FixResult(
            slide_id=slide_id,
            issues=self._checker.check_slide(slide, draft),
            repairs_remaining=left,
        )

    async def _precondition(self) -> Plan:
        plan = await self._repos.plan.load()
        if plan is None:
            raise PlanMissingError
        if plan.missing:
            raise PlanIncompleteError(plan.missing)
        if not plan.approved:
            raise PlanNotApprovedError
        return plan

    async def _generate(self, plan: Plan) -> DeckReport:
        state = await self._repos.project.load_state()
        deck = await self._repos.deck.find()
        asset_warnings = await self._visuals.sync(plan.effective_theme) if self._visuals else []
        targets = [
            s
            for s in plan.slides
            if s.id not in state.built or state.built[s.id].content_hash != s.content_hash
        ]
        if not targets and deck is not None and self._is_current(plan, deck):
            await self._repos.project.save_state(state.model_copy(update={"phase": "generated"}))
            return DeckReport(
                built=0, failed=[], issues=[], warnings=asset_warnings, revision=deck.revision
            )
        results = await self._fill_all(targets, plan)
        warnings = [
            *asset_warnings,
            *(
                f"slide {s.id}: manual edits were replaced"
                for s in targets
                if s.id in state.built and state.built[s.id].edited
            ),
        ]
        return await self._commit(plan, state, deck, results, warnings)

    def _is_current(self, plan: Plan, deck: Deck) -> bool:
        return deck.theme == plan.effective_theme and [s.id for s in deck.slides] == [
            s.id for s in plan.slides
        ]

    async def _commit(
        self,
        plan: Plan,
        state: BuildState,
        deck: Deck | None,
        results: list[FilledSlide],
        warnings: list[str],
    ) -> DeckReport:
        base = deck.revision if deck else 0
        revision = base + 1
        fresh = {r.draft.id: r for r in results if r.slide is not None}
        old = {s.id: s for s in deck.slides} if deck else {}
        slides: list[Slide] = []
        built: dict[str, BuiltSlide] = {}
        for draft in plan.slides:
            if draft.id in fresh:
                slide = fresh[draft.id].slide
                built[draft.id] = BuiltSlide(
                    content_hash=draft.content_hash,
                    revision=revision,
                    warnings=fresh[draft.id].warnings,
                )
            elif draft.id in old:
                slide = old[draft.id]
                built[draft.id] = state.built[draft.id]
            else:
                continue
            if slide is not None:
                slides.append(slide.numbered(len(slides) + 1))
        new_deck = Deck(
            revision=base,
            theme=plan.effective_theme,
            palette=THEMES[plan.effective_theme],
            font=FONT,
            slides=slides,
        )
        await self._revisions.commit(
            new_deck, state.model_copy(update={"phase": "generated", "built": built})
        )
        issues = self._checker.check_deck(new_deck, plan)
        failed = [r.draft.id for r in results if r.slide is None]
        all_warnings = warnings + [w for r in results for w in r.warnings]
        return DeckReport(
            built=len(fresh), failed=failed, issues=issues, warnings=all_warnings, revision=revision
        )

    def _valid(self, kind: str | None) -> str:
        kind = self._catalog.resolve(kind)
        return kind if kind is not None and kind in self._catalog else FALLBACK_KIND

    async def _fill_all(self, targets: list[SlideDraft], plan: Plan) -> list[FilledSlide]:
        gate = asyncio.Semaphore(self._concurrency)

        async def one(index: int, draft: SlideDraft) -> FilledSlide:
            async with gate:
                filled = await self._fill(draft, plan, "")
            await self._sink.emit(
                DeckProgress(
                    index=index, total=len(targets), slide_id=draft.id, kind=draft.kind or ""
                )
            )
            return filled

        return list(await asyncio.gather(*(one(i, d) for i, d in enumerate(targets, 1))))

    async def _has_broken_asset(self, draft: SlideDraft) -> bool:
        image = draft.content.image
        if image is None or not image.startswith(f"{ASSET_DIR}/"):
            return False
        return self._visuals is None or (not await self._visuals.usable(image))

    async def _fill(self, draft: SlideDraft, plan: Plan, feedback: str) -> FilledSlide:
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

    def _picture_warnings(self, draft: SlideDraft, kind: str) -> list[str]:
        if not draft.content.image or self._catalog.shows_picture(kind):
            return []
        return [f"slide {draft.id}: kind {kind} cannot show the picture {draft.content.image}"]

    def _feedback(self, issues: list[LayoutIssue]) -> str:
        return "Fix these layout problems: " + "; ".join(
            f"{i.message} ({i.suggestion})" for i in issues
        )

    async def _build(self, draft: SlideDraft, plan: Plan, kind: str, feedback: str) -> Slide:
        builder = self._catalog.builder(kind)
        agent = Agent(
            name=f"fill-{kind}",
            instructions=DeckPrompts().fill,
            output_type=AgentOutputSchema(
                builder.SPEC, strict_json_schema=self._catalog.strict(kind)
            ),
        )
        result = await Runner.run(
            agent,
            self._fill_prompt(draft, plan, kind, feedback),
            max_turns=FILL_MAX_TURNS,
            run_config=self._run_config,
            session=None,
        )
        spec = builder.SPEC.model_validate(result.final_output)
        slide = Slide(
            id=draft.id,
            family=self._catalog.family_of(kind),
            kind=kind,
            elements=builder.build(spec),
        )
        return slide

    def _fill_prompt(self, draft: SlideDraft, plan: Plan, kind: str, feedback: str) -> str:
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

    def _fallback(self, draft: SlideDraft, cause: str = "") -> FilledSlide:
        result = self._fallbacks.build(draft, cause=cause)
        return FilledSlide(draft, result.slide, result.warnings)
