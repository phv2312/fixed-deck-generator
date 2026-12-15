from decks.models.theme import ThemeName
from decks.slides.measure import LayoutMeasurer
from decks.slides.models import Issue, SlideHtml


class SlideChecker:
    """The checks of a slide that need no model: the layout in Chrome."""

    def __init__(self, measurer: LayoutMeasurer) -> None:
        self._measurer = measurer

    async def check(self, slide: SlideHtml, theme: ThemeName) -> list[Issue]:
        """The issues of one slide."""
        return (await self._measurer.measure([slide], theme))[0]

    async def check_all(self, slides: list[SlideHtml], theme: ThemeName) -> list[list[Issue]]:
        """The issues of each slide, in order. Chrome lays out all slides in one page."""
        if not slides:
            return []
        return await self._measurer.measure(slides, theme)
