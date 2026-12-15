import tempfile
from collections.abc import Mapping
from pathlib import Path

from decks.models.theme import ThemeName
from decks.slides.chrome import Chrome
from decks.slides.models import SlideHtml
from decks.slides.pages import DeckPages


class SlideRenderer:
    """Render one slide to a 1280 x 720 PNG with headless Chrome."""

    def __init__(self, chrome: Chrome, pages: DeckPages) -> None:
        self._chrome = chrome
        self._pages = pages
        self._script = pages.asset("shot.js")

    async def png(
        self, slide: SlideHtml, theme: ThemeName, *, images: Mapping[str, str] | None = None
    ) -> bytes:
        page = self._pages.render([slide], theme, title="shot", script=self._script, images=images)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "slide.html"
            path.write_text(page, encoding="utf-8")
            return await self._chrome.screenshot(path)
