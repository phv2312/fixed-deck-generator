from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from decks.agents.exceptions import LastSlideError
from decks.agents.interview.services.variety import VarietyPolicy
from decks.builders.templates import TemplateLibrary
from decks.models.plan import ContentBlock, Plan
from decks.models.slides import Deck
from decks.repos import DeckRepository, PlanRepository
from decks.repos.exceptions import SlideNotFoundError

TEMPLATE_PURPOSE = "Added from a template"


@dataclass(frozen=True)
class NewSlide:
    template_id: str
    after_id: str | None = None


@dataclass(frozen=True)
class OpsResult:
    revision: int
    slide_id: str
    slide_ids: list[str]
    variety: list[str]


# The caller must hold the write lock of the project.
class SlideOps:
    def __init__(
        self,
        plan: PlanRepository,
        deck: DeckRepository,
        variety: VarietyPolicy,
        templates: TemplateLibrary,
    ) -> None:
        self._plan = plan
        self._deck = deck
        self._variety = variety
        self._templates = templates

    async def add(self, new: NewSlide) -> OpsResult:
        template = self._templates.get(new.template_id)
        deck = await self._deck.get()
        position = deck.position_after(new.after_id)
        if position is None:
            raise SlideNotFoundError(str(new.after_id))  # ``None`` always has a position
        async with self._restoring(deck):
            draft, plan = await self._plan.add_slide(
                after_id=new.after_id,
                purpose=TEMPLATE_PURPOSE,
                title=str(template.spec.get("title") or template.title),
                kind=template.kind,
                content=ContentBlock(),
            )
            slide = self._templates.slide(template.id, draft.id)
            slides = [*deck.slides[:position], slide, *deck.slides[position:]]
            revision = await self._deck.commit(deck.with_slides(slides))
        return self._result(revision, slide.id, [s.id for s in slides], plan)

    async def remove(self, slide_id: str) -> OpsResult:
        deck = await self._deck.get()
        slides = [s for s in deck.slides if s.id != slide_id]
        if len(slides) == len(deck.slides):
            raise SlideNotFoundError(slide_id)
        if not slides:
            raise LastSlideError(slide_id)
        async with self._restoring(deck):
            plan = await self._plan.remove_slide(slide_id)
            revision = await self._deck.commit(deck.with_slides(slides))
        return self._result(revision, slide_id, [s.id for s in slides], plan)

    @asynccontextmanager
    async def _restoring(self, deck: Deck) -> AsyncGenerator[None]:
        plan = await self._plan.get()
        try:
            yield
        except BaseException:
            await self._deck.save(deck)
            await self._plan.save(plan)
            raise

    def _result(self, revision: int, slide_id: str, ids: list[str], plan: Plan) -> OpsResult:
        advice = self._variety.violations(plan, complete=True)
        return OpsResult(revision, slide_id, ids, [v.line for v in advice])
