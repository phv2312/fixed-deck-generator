from collections.abc import Mapping

from agents import RunConfig

from decks import limits
from decks.agents.context import ProjectContext
from decks.agents.deck.services.generator import DeckGenerator
from decks.agents.deck.services.images import SlideImages
from decks.agents.deck.services.placeholder import SlidePlaceholder
from decks.agents.deck.services.slide_ops import BLANK_TITLE, OpsResult, SlideOps
from decks.agents.deck.services.writer import SlideWriter
from decks.agents.element.services import ElementAiEditor
from decks.agents.exceptions import DeckNotReadyError
from decks.agents.usage import UsageMeter
from decks.api.deck.exceptions import (
    SlideIndexNotFoundError,
    StaleDeckRevisionError,
)
from decks.api.deck.models import SlidePage
from decks.jobs.services import DeckJobs
from decks.models.review import Verdict
from decks.models.slides import Deck, Slide
from decks.repos import ProjectRepositories, Repos
from decks.slides.models import SlideHtml
from decks.slides.pages import DeckPages


class DeckService:
    def __init__(
        self,
        repositories: ProjectRepositories,
        *,
        element_ai: ElementAiEditor,
        pages: DeckPages,
        writer: SlideWriter,
        run_config: RunConfig,
        jobs: DeckJobs,
    ) -> None:
        self._repositories = repositories
        self._element_ai = element_ai
        self._pages = pages
        self._writer = writer
        self._run_config = run_config
        self._jobs = jobs

    async def get(self, project_id: str) -> Deck:
        repos = await self._repositories.for_project(project_id)
        return await repos.deck.get()

    async def slide_page(self, project_id: str, index: int, known_etag: str | None) -> SlidePage:
        """The full page of one slide, or only its tag when ``known_etag`` is still current."""
        repos = await self._repositories.for_project(project_id)
        deck = await repos.deck.get()
        slide = self._slide(repos, deck, index)
        etag = f"{deck.revision}-{index}"
        if etag == known_etag:
            return SlidePage(etag, None)
        shown = SlideHtml(text=slide.html)
        images = await SlideImages(repos.assets).uris(shown.asset_names)
        html = self._pages.render(
            [shown], deck.theme, title=f"Slide {index + 1}", images=images, first_page=index + 1
        )
        return SlidePage(etag, html)

    async def preview_page(self, project_id: str, html: str, number: int) -> str:
        """The page of a slide that is not saved, in the theme of the plan. Nothing is stored."""
        repos = await self._repositories.for_project(project_id)
        shown = SlideHtml.parse(html).without_page_number()
        images = await SlideImages(repos.assets).uris(shown.asset_names)
        theme = (await repos.plan.get()).effective_theme
        return self._pages.render(
            [shown], theme, title=f"Slide {number}", images=images, first_page=number
        )

    async def save_slide(self, project_id: str, index: int, html: str, base_revision: int) -> Deck:
        repos = await self._repositories.for_project(project_id)
        deck = await self._current(repos, base_revision)
        slide = self._slide(repos, deck, index)
        uris = await SlideImages(repos.assets).uris(SlideHtml(text=slide.html).asset_names)
        checked = self._checked(html, uris)
        await repos.deck.commit(
            deck.with_slide(index, Slide(id=slide.id, html=checked.text, edited=True))
        )
        return await repos.deck.get()

    async def add_slide(
        self,
        project_id: str,
        mode: str,
        index: int,
        instruction: str | None,
        base_revision: int,
    ) -> Deck:
        repos = await self._repositories.for_project(project_id)
        deck = await self._current(repos, base_revision)
        await self._require_generated(repos)
        if index > len(deck.slides) or (mode == "duplicate" and index == 0):
            raise SlideIndexNotFoundError(project_id, index)
        after_id = deck.slides[index - 1].id if index > 0 else None
        ops = SlideOps(repos.plan, repos.deck)
        if mode == "duplicate":
            result = await ops.duplicate(after_id or "")
        elif mode == "ai":
            await repos.usage.ensure_available()
            result = await self._write_new(repos, ops, after_id, instruction or "")
        else:
            result = await ops.add_blank(after_id)
        if mode != "ai":
            await self._place_first(ops, result.slide_id, after_id, deck)
        return await repos.deck.get()

    async def remove_slide(self, project_id: str, index: int, base_revision: int) -> Deck:
        repos = await self._repositories.for_project(project_id)
        deck = await self._current(repos, base_revision)
        slide = self._slide(repos, deck, index)
        await self._require_generated(repos)
        await SlideOps(repos.plan, repos.deck).remove(slide.id)
        return await repos.deck.get()

    async def move_slide(self, project_id: str, index: int, to: int, base_revision: int) -> Deck:
        repos = await self._repositories.for_project(project_id)
        deck = await self._current(repos, base_revision)
        slide = self._slide(repos, deck, index)
        if to >= len(deck.slides):
            raise SlideIndexNotFoundError(project_id, to)
        await self._require_generated(repos)
        rest = [s for s in deck.slides if s.id != slide.id]
        after_id = rest[to - 1].id if to > 0 else None
        await SlideOps(repos.plan, repos.deck).move(slide.id, after_id)
        return await repos.deck.get()

    async def ai_edit(self, project_id: str, index: int, outer_html: str, instruction: str) -> str:
        """The new HTML of one element. The deck is not changed: the client saves the slide."""
        repos = await self._repositories.for_project(project_id)
        slide = self._slide(repos, await repos.deck.get(), index)
        await repos.usage.ensure_available()
        meter = UsageMeter()
        # The page that the client edits shows data URIs. The model sees and returns ``assets/``.
        uris = await SlideImages(repos.assets).uris(SlideHtml(text=slide.html).asset_names)
        outer = SlideHtml(text=outer_html).without_page_number().with_asset_names(uris)

        async def budget_check() -> None:
            await repos.usage.ensure_available(meter.total)

        try:
            edited = await self._element_ai.edit(
                outer.text, instruction, slide.html, meter=meter, budget_check=budget_check
            )
            return SlideHtml(text=edited).with_images(uris).text
        finally:
            await repos.usage.record(meter.total)  # the tokens are used, also when the edit failed

    @staticmethod
    async def _place_first(ops: SlideOps, slide_id: str, after_id: str | None, deck: Deck) -> None:
        """An insert without a previous slide goes last: move it to the start."""
        if after_id is None and deck.slides:
            await ops.move(slide_id, None)

    async def _write_new(
        self, repos: Repos, ops: SlideOps, after_id: str | None, instruction: str
    ) -> OpsResult:
        deck, plan = await repos.deck.get(), await repos.plan.get()
        context = ProjectContext.create(repos, writer=self._writer, run_config=self._run_config)
        try:
            result = await ops.insert(
                SlidePlaceholder.html(BLANK_TITLE),
                after_id=after_id,
                title=instruction[: limits.AI_SLIDE_TITLE_CHARS.value],
                purpose=instruction,
            )
            # The writer must see the slide at its place, so move it before it draws.
            await self._place_first(ops, result.slide_id, after_id, deck)
            await DeckGenerator.from_context(context).rewrite(
                await repos.plan.get(),
                result.slide_id,
                instruction,
                directives=(await repos.memory.get()).directives,
            )
        except BaseException:
            await repos.deck.save(deck)
            await repos.plan.save(plan)
            raise
        finally:
            await repos.usage.record(context.meter.total)
        await self._ask_findings(repos, result.slide_id)
        return result

    async def _ask_findings(self, repos: Repos, slide_id: str) -> None:
        """Ask the user what the reviewer of the new slide cannot decide."""
        deck = await repos.deck.get()
        slide = deck.slide(slide_id)
        if slide is None:
            return
        log = await repos.review.log()
        if verdict := log.verdicts.get(Verdict.hash_of(slide.html, deck.theme)):
            await self._jobs.ask_findings(repos.project_id, slide_id, verdict)

    def _checked(self, html: str, uris: Mapping[str, str]) -> SlideHtml:
        return SlideHtml.parse(html).without_page_number().with_asset_names(uris)

    async def _current(self, repos: Repos, base_revision: int) -> Deck:
        deck = await repos.deck.get()
        if base_revision != deck.revision:
            raise StaleDeckRevisionError(base_revision, deck.revision)
        return deck

    async def _require_generated(self, repos: Repos) -> None:
        phase = (await repos.plan.get()).phase(await repos.project.phase())
        if phase != "generated":
            raise DeckNotReadyError(phase)

    @staticmethod
    def _slide(repos: Repos, deck: Deck, index: int) -> Slide:
        if not 0 <= index < len(deck.slides):
            raise SlideIndexNotFoundError(repos.project_id, index)
        return deck.slides[index]
