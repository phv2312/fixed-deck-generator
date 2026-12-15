import html
import json
import re
import tempfile
from pathlib import Path

from decks.models.theme import ThemeName
from decks.prompting.services import PromptTemplates
from decks.slides.canvas import CANVAS_H, CANVAS_W, MIN_FONT, TAKE_TOP
from decks.slides.chrome import Chrome
from decks.slides.exceptions import ChromeFailedError
from decks.slides.models import Issue, SlideHtml
from decks.slides.pages import TEMPLATES, DeckPages

_RESULT = re.compile(r'<pre id="measure">(.*?)</pre>', re.DOTALL)


class LayoutMeasurer:
    """Lay the slides out in headless Chrome and report what the static rules cannot see.

    It finds text that leaves its box, boxes that leave the canvas, content inside the takeaway
    zone and overlapping texts. The measuring page is the deck page with ``measure.js``.
    """

    def __init__(self, chrome: Chrome, pages: DeckPages) -> None:
        self._chrome = chrome
        self._pages = pages
        self._script = PromptTemplates(TEMPLATES).render(
            "measure.js.j2",
            width=CANVAS_W,
            height=CANVAS_H,
            take_top=TAKE_TOP,
            min_font=MIN_FONT,
        )

    async def measure(self, slides: list[SlideHtml], theme: ThemeName) -> list[list[Issue]]:
        """The layout issues of each slide, in the order of ``slides``."""
        page = self._pages.render(slides, theme, title="measure", script=self._script)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "measure.html"
            path.write_text(page, encoding="utf-8")
            dom = await self._chrome.dump_dom(path)
        match = _RESULT.search(dom)
        if match is None:
            raise ChromeFailedError(detail="no measurement in the page")
        found: list[list[Issue]] = [[] for _ in slides]
        for item in json.loads(html.unescape(match.group(1))):
            found[item["slide"] - 1].append(Issue(code=item["code"], message=item["message"]))
        return found
