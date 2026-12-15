from decks.builders.base import BaseBuilder
from decks.builders.charts import ChartRenderer
from decks.builders.common import bullets
from decks.builders.data.chart.spec import ChartSlide
from decks.design import BODY_BOTTOM, BODY_H, BODY_TOP, CONTENT_W, GUTTER, MARGIN, RADIUS, TYPE
from decks.models.elements import Element, Shape, Text

SIDE_W = 340


class ChartBuilder(BaseBuilder[ChartSlide]):
    TYPE = "chart"
    DESCRIPTION = (
        "Use this slide for numbers over time or across categories. It supports column, stacked, "
        "bar, hstacked, bar100, line, doughnut and waterfall charts. Up to 3 readings can sit "
        "beside the chart. Data goes here; a chart is never drawn as a picture."
    )
    SPEC = ChartSlide

    def build(self, spec: ChartSlide) -> list[Element]:
        els = spec.frame()
        renderer = ChartRenderer(spec.chart)
        if not spec.readings:
            return [*els, *renderer.draw(MARGIN, BODY_TOP, CONTENT_W, BODY_H)]
        width = CONTENT_W - SIDE_W - GUTTER
        x = MARGIN + width + GUTTER
        els += renderer.draw(MARGIN, BODY_TOP, width, BODY_H)
        els.append(Shape(x=x, y=BODY_TOP, w=SIDE_W, h=BODY_H, fill="tint", radius=RADIUS["md"]))
        els.append(
            Text(
                x=x + 20,
                y=BODY_TOP + 20,
                w=SIDE_W - 40,
                h=BODY_BOTTOM - BODY_TOP - 40,
                text=bullets(spec.readings),
                font_size=TYPE["lead"],
            )
        )
        return els
