from decks.builders.base import BaseBuilder
from decks.builders.common import background, deco_blocks, mid_text
from decks.builders.frame.cover.spec import CoverSlide
from decks.design import LINE_HEIGHT, MARGIN_WIDE, TYPE, W
from decks.models.elements import Element, Shape, Text
from decks.text_metrics import TextMetrics

TEXT_W = 900


class CoverBuilder(BaseBuilder[CoverSlide]):
    TYPE = "cover"
    DESCRIPTION = (
        "Use this slide first. It shows the deck title, a one-line subtitle and a byline on a "
        "dark background. Use it once."
    )
    SPEC = CoverSlide

    def build(self, spec: CoverSlide) -> list[Element]:
        fit = TextMetrics().fit_font_size(
            spec.title, TYPE["display"], (TEXT_W, 300), TYPE["h2"], bold=True, snap=True
        )
        title_h = fit.lines * fit.size * LINE_HEIGHT
        sub_h = 64 if spec.subtitle else 0
        y0 = 250 - (title_h + sub_h) / 2
        els: list[Element] = [*background("primary")]
        els.append(Shape(x=MARGIN_WIDE, y=y0 - 36, w=96, h=8, fill="accent"))
        els.append(
            Text(
                x=MARGIN_WIDE,
                y=y0,
                w=TEXT_W,
                h=title_h + 8,
                text=spec.title,
                font_size=fit.size,
                bold=True,
                color="bg",
            )
        )
        if spec.subtitle:
            els.append(
                Text(
                    x=MARGIN_WIDE,
                    y=y0 + title_h + 20,
                    w=TEXT_W,
                    h=64,
                    text=spec.subtitle,
                    font_size=TYPE["lead"],
                    color="light",
                )
            )
        if spec.byline:
            els.append(
                mid_text(
                    x=MARGIN_WIDE,
                    y=620,
                    w=W - 2 * MARGIN_WIDE - 360,
                    h=32,
                    text=spec.byline,
                    font_size=TYPE["body"],
                    color="light",
                )
            )
        els += deco_blocks()
        return els
