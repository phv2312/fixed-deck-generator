import asyncio

from decks.api.pages import EMBEDDED_PAGE
from decks.builders.templates import SlideTemplate, TemplateLibrary
from decks.models.theme import ThemeName
from decks.render.htmldoc.services import HtmlRenderer


class TemplateService:
    """List the sample slides and render their previews."""

    def __init__(self, library: TemplateLibrary) -> None:
        self._library = library

    def page(
        self, *, family: str | None, q: str | None, limit: int, offset: int
    ) -> tuple[list[SlideTemplate], int]:
        """Return one page of the templates that match, and how many match.

        ``q`` matches the id, the title and the description, without regard to case.
        """
        needle = (q or "").casefold()
        found = [
            t
            for t in self._library.all()
            if (family is None or t.family == family)
            and needle in f"{t.id} {t.title} {t.description}".casefold()
        ]
        return found[offset : offset + limit], len(found)

    async def html(self, template_id: str, theme: ThemeName) -> str:
        """Return the HTML page of the sample slide in ``theme``."""
        return await asyncio.to_thread(self._render, template_id, theme)

    def _render(self, template_id: str, theme: ThemeName) -> str:
        deck = self._library.preview(template_id, theme)
        return HtmlRenderer(deck, EMBEDDED_PAGE).slide_document(0)
