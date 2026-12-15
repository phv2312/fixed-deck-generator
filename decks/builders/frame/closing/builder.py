from decks.builders.base import BaseBuilder
from decks.builders.common import background, mid_text
from decks.builders.frame.closing.spec import ClosingSlide
from decks.design import LINE_HEIGHT, MARGIN_WIDE, RULE, TYPE, W
from decks.models.elements import Element, Line, Text
from decks.text_metrics import TextMetrics

ROW_H = 80


class ClosingBuilder(BaseBuilder[ClosingSlide]):
    TYPE = "closing"
    DESCRIPTION = (
        "Use this slide last. It shows the decision or action that the deck asks for and 1 to 4 "
        "next steps on a dark background."
    )
    SPEC = ClosingSlide

    def build(self, spec: ClosingSlide) -> list[Element]:
        width = W - 2 * MARGIN_WIDE
        fit = TextMetrics().fit_font_size(
            spec.title, TYPE["h1"], (width, 120), TYPE["h3"], bold=True, snap=True
        )
        els: list[Element] = [*background("primary")]
        els.append(
            Text(
                x=MARGIN_WIDE,
                y=110,
                w=width,
                h=fit.lines * fit.size * LINE_HEIGHT + 8,
                text=spec.title,
                font_size=fit.size,
                bold=True,
                color="bg",
            )
        )
        top = 290
        for i, point in enumerate(spec.points):
            y = top + i * ROW_H
            els.append(
                Line(
                    x1=MARGIN_WIDE,
                    y1=y,
                    x2=W - MARGIN_WIDE,
                    y2=y,
                    color="light",
                    width=RULE["hair"],
                )
            )
            els.append(
                mid_text(
                    x=MARGIN_WIDE,
                    y=y,
                    w=56,
                    h=ROW_H,
                    text=str(i + 1),
                    font_size=TYPE["h3"],
                    bold=True,
                    color="accent",
                )
            )
            els.append(
                mid_text(
                    x=MARGIN_WIDE + 56,
                    y=y,
                    w=width - 56,
                    h=ROW_H,
                    text=point,
                    font_size=TYPE["h3"],
                    color="bg",
                )
            )
        if spec.contact:
            els.append(
                mid_text(
                    x=MARGIN_WIDE,
                    y=620,
                    w=width,
                    h=32,
                    text=spec.contact,
                    font_size=TYPE["body"],
                    color="light",
                )
            )
        return els
