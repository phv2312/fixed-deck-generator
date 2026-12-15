from decks.builders.base import BaseBuilder
from decks.builders.data.table.spec import TableSlide
from decks.design import BODY_H, BODY_TOP, CONTENT_W, MARGIN, TYPE
from decks.models.elements import Element, Table
from decks.table_layout import TableLayout


class TableBuilder(BaseBuilder[TableSlide]):
    TYPE = "table"
    DESCRIPTION = (
        "Use this slide to compare 2 to 9 items on several measured attributes. One row or column "
        "can be highlighted. Put the numbers that matter in the table, not in prose."
    )
    SPEC = TableSlide

    def __init__(self, layout: TableLayout | None = None) -> None:
        self._layout = layout or TableLayout()

    def build(self, spec: TableSlide) -> list[Element]:
        table = Table(
            x=MARGIN,
            y=BODY_TOP,
            w=CONTENT_W,
            h=BODY_H,
            rows=[list(spec.header), *(list(row) for row in spec.rows)],
            font_size=TYPE["lead"],
            align=spec.align,
            rules="lines",
            highlight_row=spec.highlight_row,
            highlight_col=spec.highlight_col,
        )
        return [*spec.frame(), self._layout.relaid(table)]
