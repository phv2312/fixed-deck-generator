import asyncio
import base64
from collections.abc import Callable
from uuid import uuid4

from pydantic import TypeAdapter, ValidationError

from decks.agents.catalog import SlideCatalog
from decks.agents.element.services import ElementAiEditor
from decks.agents.events import EventSink
from decks.agents.interview.services.interview import InterviewService
from decks.agents.interview.services.variety import VarietyPolicy
from decks.agents.services.checker import DeckChecker
from decks.agents.services.deck_editor import DeckEditor
from decks.agents.services.revisions import DeckRevisions
from decks.agents.services.slide_ops import NewSlide, OpsResult, SlideOps
from decks.api.deck.exceptions import (
    ElementIdNotFoundError,
    InvalidElementChangeError,
    SlideIndexNotFoundError,
    StaleDeckRevisionError,
)
from decks.api.deck.models import (
    NEW_DEFAULTS,
    NEW_TYPES,
    READ_ONLY_FIELDS,
    DeckInfo,
    EditResult,
    ElementInfo,
    NewKind,
    SlideDigest,
    SlideHtml,
    SlideInfo,
)
from decks.api.pages import EMBEDDED_PAGE
from decks.builders.templates import TemplateLibrary
from decks.models.elements import Element, Image, ImageSource, Table
from decks.models.slides import Deck, Slide, ZMove
from decks.render.htmldoc.services import HtmlRenderer
from decks.repos import ProjectRepositories, Repos
from decks.table_layout import TableLayout
from decks.visuals.service import VisualService

SAFE_IMAGE_PREFIXES = ("http://", "https://", "data:image/")
ROWS = TypeAdapter(list[list[str]])


def new_element_id() -> str:
    """Return a new element id."""
    return f"e{uuid4().hex[:8]}"


class DeckService:
    """Read the built deck and edit its elements. Each edit is saved at once."""

    def __init__(
        self,
        repositories: ProjectRepositories,
        element_ai: ElementAiEditor,
        *,
        slide_catalog: SlideCatalog,
        templates: TemplateLibrary,
        new_id: Callable[[], str] = new_element_id,
        table_layout: TableLayout | None = None,
    ) -> None:
        self._repositories = repositories
        self._element_ai = element_ai
        self._catalog = slide_catalog
        self._templates = templates
        self._new_id = new_id
        self._tables = table_layout or TableLayout()

    async def get(self, project_id: str) -> DeckInfo:
        """Return the deck with the box and the fields of every element."""
        repos = await self._repositories.for_project(project_id)
        return await self._info(repos)

    async def slide_html(
        self, project_id: str, index: int, known_revision: str | None
    ) -> SlideHtml:
        """Return the HTML page of slide ``index`` (counted from 0).

        The page is left out when ``known_revision`` is the revision of the slide, because the
        client already has that page.
        """
        repos = await self._repositories.for_project(project_id)
        return await self._slide_html(repos, index, known_revision)

    async def add_slide(
        self, project_id: str, new: NewSlide, base_revision: int | None
    ) -> OpsResult:
        """Add a slide from a template to the built deck."""
        repos = await self._repositories.for_project(project_id)
        return await self._add_slide(repos, new, base_revision)

    async def remove_slide(
        self, project_id: str, slide_id: str, base_revision: int | None
    ) -> OpsResult:
        """Remove a slide from the built deck."""
        repos = await self._repositories.for_project(project_id)
        return await self._remove_slide(repos, slide_id, base_revision)

    async def update_element(
        self,
        project_id: str,
        index: int,
        element_id: str,
        changes: dict[str, object],
        base_revision: int | None,
    ) -> EditResult:
        """Apply ``changes`` to one element."""
        return await self._edit(
            project_id,
            index,
            base_revision,
            lambda slide: (self._patched(slide, index, element_id, changes), element_id),
        )

    async def add_element(
        self,
        project_id: str,
        index: int,
        kind: NewKind,
        props: dict[str, object],
        base_revision: int | None,
    ) -> EditResult:
        """Add an element of ``kind`` on top of the slide."""
        element_id = self._new_id()
        return await self._edit(
            project_id,
            index,
            base_revision,
            lambda slide: (slide.appended(self._built(kind, element_id, props)), element_id),
        )

    async def delete_element(
        self, project_id: str, index: int, element_id: str, base_revision: int | None
    ) -> EditResult:
        """Remove one element."""

        def change(slide: Slide) -> tuple[Slide, str | None]:
            self._require(slide, index, element_id)
            return slide.without(element_id), None

        return await self._edit(project_id, index, base_revision, change)

    async def duplicate_element(
        self, project_id: str, index: int, element_id: str, base_revision: int | None
    ) -> EditResult:
        """Copy a top-level element, shifted a little, above the original."""
        copy_id = self._new_id()

        def change(slide: Slide) -> tuple[Slide, str | None]:
            self._require(slide, index, element_id)
            try:
                return slide.duplicated(element_id, copy_id), copy_id
            except KeyError as error:
                reason = "only a top-level element that is not a group can be duplicated"
                raise InvalidElementChangeError(element_id, reason) from error

        return await self._edit(project_id, index, base_revision, change)

    async def reorder_element(
        self, project_id: str, index: int, element_id: str, move: ZMove, base_revision: int | None
    ) -> EditResult:
        """Move a top-level element in the stacking order."""

        def change(slide: Slide) -> tuple[Slide, str | None]:
            self._require(slide, index, element_id)
            try:
                return slide.reordered(element_id, move), element_id
            except KeyError as error:
                reason = "only a top-level element has a stacking order"
                raise InvalidElementChangeError(element_id, reason) from error

        return await self._edit(project_id, index, base_revision, change)

    async def ai_edit(
        self,
        project_id: str,
        index: int,
        element_id: str,
        instruction: str,
        base_revision: int | None,
    ) -> EditResult:
        """Change the content of one element with an agent.

        The deck is as before when the run fails or changes nothing.
        """
        repos = await self._repositories.for_project(project_id)
        return await self._ai_edit(repos, index, element_id, instruction, base_revision)

    async def _add_slide(self, repos: Repos, new: NewSlide, base_revision: int | None) -> OpsResult:
        ops = await self._slide_ops(repos, base_revision)
        return await ops.add(new)

    async def _remove_slide(
        self, repos: Repos, slide_id: str, base_revision: int | None
    ) -> OpsResult:
        ops = await self._slide_ops(repos, base_revision)
        result = await ops.remove(slide_id)
        await self._prune_pictures(repos, await DeckRevisions(repos).load())
        return result

    async def _slide_ops(self, repos: Repos, base_revision: int | None) -> SlideOps:
        revisions = DeckRevisions(repos)
        if base_revision is not None:
            await self._current(revisions, base_revision)
        visuals = VisualService(repos.assets)
        variety = VarietyPolicy(self._catalog, visuals_available=visuals.available)
        interview = InterviewService(repos, EventSink(), self._catalog, variety=variety)
        return SlideOps(repos, interview, revisions, self._templates)

    async def _edit(
        self,
        project_id: str,
        index: int,
        base_revision: int | None,
        change: Callable[[Slide], tuple[Slide, str | None]],
    ) -> EditResult:
        repos = await self._repositories.for_project(project_id)
        return await self._apply(repos, index, base_revision, change)

    async def _apply(
        self,
        repos: Repos,
        index: int,
        base_revision: int | None,
        change: Callable[[Slide], tuple[Slide, str | None]],
    ) -> EditResult:
        revisions = DeckRevisions(repos)
        deck = await self._current(revisions, base_revision)
        updated, element_id = change(self._slide(repos, deck, index))
        revision = await revisions.commit(deck.with_slide(index, updated), edited=updated.id)
        return await self._result(repos, revision, updated, element_id)

    async def _ai_edit(
        self,
        repos: Repos,
        index: int,
        element_id: str,
        instruction: str,
        base_revision: int | None,
    ) -> EditResult:
        revisions = DeckRevisions(repos)
        deck = await self._current(revisions, base_revision)
        slide = self._slide(repos, deck, index)
        self._require(slide, index, element_id)
        snapshot = await revisions.snapshot(deck)
        try:
            await self._element_ai.edit(repos, slide.id, element_id, instruction)
            return await self._finish_ai_edit(repos, revisions, index, element_id)
        except BaseException:
            await revisions.restore(snapshot)
            await self._prune_pictures(repos, deck)
            raise

    async def _finish_ai_edit(
        self,
        repos: Repos,
        revisions: DeckRevisions,
        index: int,
        element_id: str,
    ) -> EditResult:
        deck = await revisions.load()
        await self._prune_pictures(repos, deck)
        return await self._result(repos, deck.revision, deck.slides[index], element_id)

    async def _prune_pictures(self, repos: Repos, deck: Deck) -> None:
        """Delete the pictures that an AI edit made and that neither the deck nor the plan uses."""
        plan = await repos.plan.load()
        planned = {
            s.id
            for d in (plan.slides if plan else [])
            if d.content.image and (s := ImageSource.of_path(d.content.image))
        }
        await VisualService(repos.assets).prune(deck.visual_ids | planned)

    async def _result(
        self,
        repos: Repos,
        revision: int,
        slide: Slide,
        element_id: str | None = None,
    ) -> EditResult:
        """Return the answer to an edit of ``slide``."""
        return EditResult(
            revision=revision,
            element=self._element(slide, element_id),
            issues=await DeckEditor(repos, DeckChecker()).check_slide(slide),
        )

    async def _current(self, revisions: DeckRevisions, base_revision: int | None) -> Deck:
        """Return the deck. Raise when the client edits an older revision than the saved one."""
        deck = await revisions.load()
        if base_revision is not None and base_revision != deck.revision:
            raise StaleDeckRevisionError(base_revision, deck.revision)
        return deck

    def _slide(self, repos: Repos, deck: Deck, index: int) -> Slide:
        if not 0 <= index < len(deck.slides):
            raise SlideIndexNotFoundError(repos.project_id, index)
        return deck.slides[index]

    async def _info(self, repos: Repos) -> DeckInfo:
        revisions = DeckRevisions(repos)
        deck = await revisions.load()
        plan = await repos.plan.load()
        digest = SlideDigest(deck)
        slides = []
        for index, slide in enumerate(deck.slides):
            draft = plan.slide(slide.id) if plan else None
            title = draft.title if draft else None
            slides.append(SlideInfo.of(index, slide, title, digest.of(slide)))
        return DeckInfo(
            revision=deck.revision,
            theme=deck.theme,
            width=deck.width,
            height=deck.height,
            slides=slides,
        )

    async def _slide_html(self, repos: Repos, index: int, known_revision: str | None) -> SlideHtml:
        deck = await DeckRevisions(repos).load()
        revision = SlideDigest(deck).of(self._slide(repos, deck, index))
        if revision == known_revision:
            return SlideHtml(revision=revision, html=None)
        images = await self._pictures(repos, deck.slides[index])
        renderer = HtmlRenderer(deck, EMBEDDED_PAGE, images=images)
        html = await asyncio.to_thread(renderer.slide_document, index)
        return SlideHtml(revision=revision, html=html)

    async def _pictures(self, repos: Repos, slide: Slide) -> dict[str, str]:
        """Return a data URI for each project asset that ``slide`` shows, by picture source.

        A picture that is missing keeps its source.
        """
        pictures: dict[str, str] = {}
        for element in slide.flat:
            if not isinstance(element, Image):
                continue
            if not await repos.assets.exists(element.src):
                continue
            data = base64.b64encode(await repos.assets.read(element.src)).decode()
            pictures[element.src] = f"data:image/png;base64,{data}"
        return pictures

    def _element(self, slide: Slide, element_id: str | None) -> ElementInfo | None:
        if element_id is None:
            return None
        return next((e for e in SlideInfo.elements_of(slide) if e.id == element_id), None)

    def _require(self, slide: Slide, index: int, element_id: str) -> Element:
        element = slide.element(element_id)
        if element is None:
            raise ElementIdNotFoundError(index, element_id)
        return element

    def _patched(
        self, slide: Slide, index: int, element_id: str, changes: dict[str, object]
    ) -> Slide:
        element = self._require(slide, index, element_id)
        editable = set(type(element).model_fields) - READ_ONLY_FIELDS
        unknown = sorted(set(changes) - editable)
        if not changes or unknown:
            reason = f"fields that cannot be edited: {unknown}" if unknown else "no change given"
            raise InvalidElementChangeError(element_id, reason)
        self._check_source(element_id, changes, element.src if isinstance(element, Image) else None)
        if isinstance(element, Image) and changes.get("src", element.src) != element.src:
            changes = {**changes, "source": None}  # the picture is not the one that was drawn
        try:
            return slide.patched(element_id, self._relaid(element, changes))
        except ValidationError as error:
            raise InvalidElementChangeError(element_id, self._reason(error)) from error

    def _relaid(self, element: Element, changes: dict[str, object]) -> dict[str, object]:
        """Add the layout of a table to ``changes`` when the rows get another shape."""
        if not isinstance(element, Table) or "rows" not in changes:
            return changes
        try:
            rows = ROWS.validate_python(changes["rows"])
        except ValidationError:
            return changes  # the validation of the whole element reports it
        candidate = element.model_copy(update={**changes, "rows": rows})
        # What the client sent wins over what the layout computed.
        return {**self._tables.layout_changes(element, candidate), **changes}

    def _built(self, kind: NewKind, element_id: str, props: dict[str, object]) -> Element:
        model = NEW_TYPES[kind]
        unknown = sorted(set(props) - (set(model.model_fields) - READ_ONLY_FIELDS))
        if unknown:
            raise InvalidElementChangeError(element_id, f"fields that do not exist: {unknown}")
        self._check_source(element_id, props, None)
        try:
            return model.model_validate({**NEW_DEFAULTS[kind], **props, "id": element_id})
        except ValidationError as error:
            raise InvalidElementChangeError(element_id, self._reason(error)) from error

    @staticmethod
    def _check_source(element_id: str, changes: dict[str, object], current: str | None) -> None:
        """Refuse an image source that the renderer would read from the server disk."""
        source = changes.get("src")
        if source is None or source == current:
            return
        if not (isinstance(source, str) and source.startswith(SAFE_IMAGE_PREFIXES)):
            reason = "an image source must be an http(s) URL or a data:image URI"
            raise InvalidElementChangeError(element_id, reason)

    @staticmethod
    def _reason(error: ValidationError) -> str:
        return "; ".join(
            f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
            for item in error.errors()
        )
