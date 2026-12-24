import secrets
from collections.abc import Mapping
from pathlib import Path

from decks.models.theme import FONT, THEMES, ThemeName
from decks.prompting.services import PromptTemplates
from decks.slides.models import SlideHtml

PACKAGE = Path(__file__).parent
TEMPLATES = PACKAGE / "templates"
ASSETS = PACKAGE / "assets"


class DeckPages:
    """Put slides into the page: the theme variables, the stylesheet and an optional script."""

    def __init__(self) -> None:
        self._templates = PromptTemplates(TEMPLATES)
        self._css = (ASSETS / "base.css").read_text(encoding="utf-8")

    def asset(self, name: str) -> str:
        """The text of a file in the assets folder of the package."""
        return (ASSETS / name).read_text(encoding="utf-8")

    def render(
        self,
        slides: list[SlideHtml],
        theme: ThemeName,
        *,
        title: str = "Deck",
        script: str = "",
        images: Mapping[str, str] | None = None,
        first_page: int = 1,
    ) -> str:
        """A full page with every slide in its frame.

        ``images`` maps asset names to data URIs. The first slide has the number ``first_page``.
        """
        shown = [slide.with_images(dict(images)) if images else slide for slide in slides]
        return self._templates.render(
            "deck.html.j2",
            lang="vi",
            title=title,
            palette=THEMES[theme],
            font=FONT,
            css=self._css,
            script=script,
            nonce=secrets.token_urlsafe(16),  # only this script runs, not one of a slide
            slides=[
                slide.without_meta().with_page_number(i)
                for i, slide in enumerate(shown, start=first_page)
            ],
        )
