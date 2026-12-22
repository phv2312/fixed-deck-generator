import html
import json
import re
import tempfile
from pathlib import Path

from decks import limits
from decks.models.review import content_hash
from decks.models.theme import ThemeName
from decks.prompting.services import PromptTemplates
from decks.slides.canvas import CANVAS_H, CANVAS_W, MIN_FONT, TAKE_TOP
from decks.slides.chrome import Chrome
from decks.slides.exceptions import ChromeFailedError
from decks.slides.models import Issue, SlideHtml
from decks.slides.pages import TEMPLATES, DeckPages

_RESULT = re.compile(r'<pre id="measure">(.*?)</pre>', re.DOTALL)


class LayoutMeasurer:
    """Lay the slides out in headless Chrome and report the layout problems.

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
        # The layout of the same slides never changes, and Chrome takes long to start.
        self._found: dict[str, list[list[Issue]]] = {}  # by theme and slides, oldest first

    async def measure(self, slides: list[SlideHtml], theme: ThemeName) -> list[list[Issue]]:
        """The layout issues of each slide, in the order of ``slides``."""
        key = content_hash(theme, *(s.text for s in slides))
        if key not in self._found:
            self._found[key] = await self._measure(slides, theme)
            if len(self._found) > limits.LAYOUTS_KEPT.value:
                del self._found[next(iter(self._found))]
        return [list(issues) for issues in self._found[key]]

    async def _measure(self, slides: list[SlideHtml], theme: ThemeName) -> list[list[Issue]]:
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
