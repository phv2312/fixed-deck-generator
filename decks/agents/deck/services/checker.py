from decks.models.theme import ThemeName
from decks.slides.measure import LayoutMeasurer
from decks.slides.models import Issue, SlideHtml
from decks.slides.validator import SlideValidator


class SlideChecker:
    """The checks of a slide that need no model: the static rules, then the layout in Chrome."""

    def __init__(self, validator: SlideValidator, measurer: LayoutMeasurer) -> None:
        self._validator = validator
        self._measurer = measurer

    async def check(self, slide: SlideHtml, theme: ThemeName) -> list[Issue]:
        """The issues of one slide. Chrome runs only when the static rules found no error."""
        issues = self._validator.check(slide)
        if any(i.is_error for i in issues):
            return issues
        return issues + (await self._measurer.measure([slide], theme))[0]

    async def check_all(self, slides: list[SlideHtml], theme: ThemeName) -> list[list[Issue]]:
        """The issues of each slide, in order. Chrome lays out all slides in one page."""
        found = [self._validator.check(slide) for slide in slides]
        if not slides:
            return found
        measured = await self._measurer.measure(slides, theme)
        return [static + layout for static, layout in zip(found, measured, strict=True)]
