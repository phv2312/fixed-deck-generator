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


if __name__ == "__main__":
    layout_fitter = LayoutFitter()

    # Text: is too long -> need a smaller font size
    slide = Slide(
        id="demo-slide",
        family="argument",
        kind="cards",
        elements=[
            Text(
                id="element-1",
                x=80,
                y=120,
                w=480,
                h=160,
                font_size=24,
                text=(
                    "This is a deliberately long paragraph that cannot fit in its box at the "
                    "requested font size, so the layout fitter has to shrink it. It describes "
                    "how a slide deck is generated, checked, and revised, and it keeps going "
                    "for several more sentences to make sure that the text wraps over many "
                    "lines and overflows the available height."
                ),
            )
        ],
    )

    fitted = layout_fitter.fit(slide)
    for before, after in zip(slide.elements, fitted.elements, strict=True):
        if isinstance(before, Text) and isinstance(after, Text):
            print(f"{before.id}: font_size {before.font_size} -> {after.font_size}")

    # Table: cell(s) is too long -> need adjust
    slide = Slide(
        id="demo-slide",
        family="argument",
        kind="cards",
        elements=[
            Table(
                id="element-2",
                x=80,
                y=120,
                w=480,
                h=120,
                font_size=24,
                rows=[
                    ["Stage", "What it does", "Status"],
                    ["Interview", "Collects the goal, the audience and the key messages", "Done"],
                    ["Generate", "Builds every slide from the outline and the catalog", "Running"],
                    ["Check", "Finds text and table cells that overflow their boxes", "Pending"],
                ],
            )
        ],
    )

    fitted = layout_fitter.fit(slide)
    for before, after in zip(slide.elements, fitted.elements, strict=True):
        if isinstance(before, Table) and isinstance(after, Table):
            print(f"{before.id}: font_size {before.font_size} -> {after.font_size}")
