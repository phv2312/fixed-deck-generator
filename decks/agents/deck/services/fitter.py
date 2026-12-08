from decks.models.elements import BULLET, Element, Group, Table, Text
from decks.models.slides import Slide
from decks.table_layout import TableLayout
from decks.text_metrics import TextMetrics


class LayoutFitter:
    def __init__(
        self, *, metrics: TextMetrics | None = None, tables: TableLayout | None = None
    ) -> None:
        self._metrics = metrics or TextMetrics()
        self._tables = tables or TableLayout(self._metrics)

    def fit(self, slide: Slide) -> Slide:
        return slide.model_copy(update={"elements": [self._element(e) for e in slide.elements]})

    def _element(self, element: Element) -> Element:
        if isinstance(element, Group):
            return element.model_copy(
                update={"children": [self._element(child) for child in element.children]}
            )
        if isinstance(element, Text):
            return self._text(element)
        if isinstance(element, Table):
            return self._tables.fitted(element)
        return element

    def _text(self, text: Text) -> Text:
        indent = text.font_size if BULLET in text.text else 0  # the checker counts it too
        size = self._metrics.fit_font_size(
            text.text, text.font_size, (text.w - indent, text.h), bold=text.bold
        ).size
        return text if size >= text.font_size else text.model_copy(update={"font_size": size})
