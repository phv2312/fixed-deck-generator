from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from decks.agents.deck.models import BLANK_KIND
from decks.agents.deck.services.placeholder import SlidePlaceholder
from decks.agents.exceptions import LastSlideError
from decks.models.plan import ContentBlock, Plan
from decks.models.slides import Deck, Slide
from decks.repos import DeckRepository, PlanRepository
from decks.repos.exceptions import SlideNotFoundError

BLANK_TITLE = "New slide"
BLANK_PURPOSE = "Added by hand"


@dataclass(frozen=True)
class OpsResult:
    revision: int
    slide_id: str
    slide_ids: list[str]


# The caller must hold the write lock of the project.
class SlideOps:
    """Add, copy, remove and move the slides of the deck. The plan follows the deck."""

    def __init__(self, plan: PlanRepository, deck: DeckRepository) -> None:
        self._plan = plan
        self._deck = deck

    async def insert(
        self,
        html: str,
        *,
        after_id: str | None,
        title: str,
        purpose: str,
        kind: str,
        content: ContentBlock | None = None,
    ) -> OpsResult:
        """Add a slide with ``html`` after ``after_id``, or at the end when it is ``None``."""
        deck = await self._deck.get()
        position = deck.position_after(after_id)
        if position is None:
            raise SlideNotFoundError(str(after_id))
        async with self._restoring(deck):
            draft, _ = await self._plan.add_slide(
                after_id=after_id,
                purpose=purpose,
                title=title,
                kind=kind,
                content=content or ContentBlock(),
            )
            slide = Slide(id=draft.id, html=html)
            slides = [*deck.slides[:position], slide, *deck.slides[position:]]
            revision = await self._deck.commit(deck.with_slides(slides))
        return OpsResult(revision, slide.id, [s.id for s in slides])

    async def add_blank(self, after_id: str | None) -> OpsResult:
        html = SlidePlaceholder.html(BLANK_TITLE)
        return await self.insert(
            html, after_id=after_id, title=BLANK_TITLE, purpose=BLANK_PURPOSE, kind=BLANK_KIND
        )

    async def duplicate(self, slide_id: str) -> OpsResult:
        """Add a copy of the slide right after it."""
        plan = await self._plan.get()
        draft, source = plan.slide(slide_id), (await self._deck.get()).slide(slide_id)
        if draft is None or source is None:
            raise SlideNotFoundError(slide_id)
        return await self.insert(
            source.html,
            after_id=slide_id,
            title=draft.title,
            purpose=draft.purpose,
            kind=draft.kind or BLANK_KIND,
            content=draft.content,  # a later rewrite of the whole deck draws the copy from it
        )

    async def remove(self, slide_id: str) -> OpsResult:
        deck = await self._deck.get()
        slides = [s for s in deck.slides if s.id != slide_id]
        if len(slides) == len(deck.slides):
            raise SlideNotFoundError(slide_id)
        if not slides:
            raise LastSlideError(slide_id)
        async with self._restoring(deck):
            await self._plan.remove_slide(slide_id)
            revision = await self._deck.commit(deck.with_slides(slides))
        return OpsResult(revision, slide_id, [s.id for s in slides])

    async def move(self, slide_id: str, after_id: str | None) -> OpsResult:
        """Move the slide after ``after_id``, or to the start when it is ``None``."""
        deck = await self._deck.get()
        slide = deck.slide(slide_id)
        rest = [s for s in deck.slides if s.id != slide_id]
        if slide is None or (after_id is not None and after_id not in {s.id for s in rest}):
            raise SlideNotFoundError(str(after_id) if slide else slide_id)
        at = 0 if after_id is None else [s.id for s in rest].index(after_id) + 1
        slides = [*rest[:at], slide, *rest[at:]]
        async with self._restoring(deck):
            await self._plan.move_slide(slide_id, after_id)
            revision = await self._deck.commit(deck.with_slides(slides))
        return OpsResult(revision, slide_id, [s.id for s in slides])

    @asynccontextmanager
    async def _restoring(self, deck: Deck) -> AsyncGenerator[None]:
        plan: Plan = await self._plan.get()
        try:
            yield
        except BaseException:
            await self._deck.save(deck)
            await self._plan.save(plan)
            raise
