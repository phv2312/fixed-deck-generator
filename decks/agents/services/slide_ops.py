"""Change the list of slides of a built deck: the plan, the deck and the build state together."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from decks.agents.exceptions import DeckNotReadyError, LastSlideError, SlideNotFoundError
from decks.agents.interview.services.interview import InterviewService
from decks.agents.services.revisions import DeckRevisions
from decks.builders.templates import TemplateLibrary
from decks.models.build import BuiltSlide
from decks.models.plan import ContentBlock, Plan
from decks.models.slides import Deck
from decks.repos import Repos

TEMPLATE_PURPOSE = "Added from a template"


@dataclass(frozen=True)
class NewSlide:
    """A slide to add from a template. ``after_id`` of ``None`` means the end of the deck."""

    template_id: str
    after_id: str | None = None


@dataclass(frozen=True)
class OpsResult:
    """The deck after a change of its slides."""

    revision: int
    slide_id: str
    """The slide that was added or removed."""
    slide_ids: list[str]
    variety: list[str]


class SlideOps:
    """Add and remove slides of a built deck. The caller holds the write lock of the project.

    A change keeps the phase ``generated`` and the approval of the plan. A change that fails
    leaves the plan, the deck and the build state as they were.
    """

    def __init__(
        self,
        repos: Repos,
        interview: InterviewService,
        revisions: DeckRevisions,
        templates: TemplateLibrary,
    ) -> None:
        self._repos = repos
        self._interview = interview
        self._revisions = revisions
        self._templates = templates

    async def add(self, new: NewSlide) -> OpsResult:
        """Add the sample slide of a template, with its placeholder content. No model runs.

        Raises:
            TemplateNotFoundError: If the library has no such template.
            DeckNotReadyError: If the deck is not generated.
            DeckMissingError: If the project has no deck.
            SlideNotFoundError: If the deck has no slide ``new.after_id``.
        """
        template = self._templates.get(new.template_id)
        deck = await self._ready_deck()
        position = self._position(deck, new.after_id)
        async with self._restoring(deck):
            change = await self._interview.add_slide(
                after_id=new.after_id,
                purpose=TEMPLATE_PURPOSE,
                title=str(template.spec.get("title") or template.title),
                kind=template.kind,
                content=ContentBlock(),
                keep_phase=True,
            )
            slide = self._templates.slide(template.id, change.draft.id)
            slides = [*deck.slides[:position], slide, *deck.slides[position:]]
            built = BuiltSlide(content_hash=change.draft.content_hash, revision=deck.revision + 1)
            state = await self._repos.project.load_state()
            revision = await self._revisions.commit(
                deck.with_slides(slides),
                state.model_copy(update={"built": {**state.built, slide.id: built}}),
            )
        return self._result(revision, slide.id, [s.id for s in slides], change.plan)

    async def remove(self, slide_id: str) -> OpsResult:
        """Remove a slide from the deck and the plan, also when it was edited by hand.

        Raises:
            DeckNotReadyError: If the deck is not generated.
            DeckMissingError: If the project has no deck.
            SlideNotFoundError: If the deck has no slide ``slide_id``.
            LastSlideError: If it is the only slide.
        """
        deck = await self._ready_deck()
        slides = [s for s in deck.slides if s.id != slide_id]
        if len(slides) == len(deck.slides):
            raise SlideNotFoundError(slide_id)
        if not slides:
            raise LastSlideError(slide_id)
        async with self._restoring(deck):
            plan = await self._interview.remove_slide(slide_id, keep_phase=True)
            state = await self._repos.project.load_state()
            built = {key: value for key, value in state.built.items() if key != slide_id}
            revision = await self._revisions.commit(
                deck.with_slides(slides), state.model_copy(update={"built": built})
            )
        return self._result(revision, slide_id, [s.id for s in slides], plan)

    async def _ready_deck(self) -> Deck:
        state = await self._repos.project.load_state()
        if state.phase != "generated":
            raise DeckNotReadyError(state.phase)
        return await self._revisions.load()

    @asynccontextmanager
    async def _restoring(self, deck: Deck) -> AsyncGenerator[None]:
        """Put the plan, the deck and the build state back when the block fails."""
        plan = await self._interview.read()
        snapshot = await self._revisions.snapshot(deck)
        try:
            yield
        except BaseException:
            await self._revisions.restore(snapshot)
            await self._repos.plan.save(plan)
            raise

    def _position(self, deck: Deck, after_id: str | None) -> int:
        if after_id is None:
            return len(deck.slides)
        for index, slide in enumerate(deck.slides):
            if slide.id == after_id:
                return index + 1
        raise SlideNotFoundError(after_id)

    def _result(self, revision: int, slide_id: str, ids: list[str], plan: Plan) -> OpsResult:
        advice = self._interview.variety(plan, complete=True)
        return OpsResult(revision, slide_id, ids, [v.line for v in advice])
