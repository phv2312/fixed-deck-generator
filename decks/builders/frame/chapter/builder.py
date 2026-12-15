from decks.builders.base import BaseBuilder
from decks.builders.common import background, mid_text
from decks.builders.frame.chapter.spec import ChapterSlide
from decks.design import LINE_HEIGHT, MARGIN_WIDE, RULE, TYPE, W
from decks.models.elements import Element, Line, Text
from decks.text_metrics import TextMetrics

LEFT_W = 480
LIST_X = 640
ROW_H = 72


class ChapterBuilder(BaseBuilder[ChapterSlide]):
    TYPE = "chapter"
    DESCRIPTION = (
        "Use this slide to open a part of the deck, or as the agenda. It shows a large title, an "
        "optional chapter number and up to 6 questions that the part answers."
    )
    SPEC = ChapterSlide

    def build(self, spec: ChapterSlide) -> list[Element]:
        els: list[Element] = [*background("tint")]
        y = 250 if spec.items else 290
        if spec.number:
            els.append(
                Text(
                    x=MARGIN_WIDE,
                    y=y - 130,
                    w=LEFT_W,
                    h=120,
                    text=spec.number,
                    font_size=TYPE["hero"],
                    bold=True,
                    color="accent",
                )
            )
        width = LEFT_W if spec.items else W - 2 * MARGIN_WIDE
        fit = TextMetrics().fit_font_size(
            spec.title, TYPE["h1"], (width, 200), TYPE["h3"], bold=True, snap=True
        )
        els.append(
            Text(
                x=MARGIN_WIDE,
                y=y,
                w=width,
                h=fit.lines * fit.size * LINE_HEIGHT + 8,
                text=spec.title,
                font_size=fit.size,
                bold=True,
                color="primary",
            )
        )
        top = 360 - len(spec.items) * ROW_H / 2
        for i, item in enumerate(spec.items):
            row_y = top + i * ROW_H
            els.append(
                Line(
                    x1=LIST_X,
                    y1=row_y,
                    x2=W - MARGIN_WIDE,
                    y2=row_y,
                    color="grid",
                    width=RULE["hair"],
                )
            )
            els.append(
                mid_text(
                    x=LIST_X,
                    y=row_y,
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
                    x=LIST_X + 56,
                    y=row_y,
                    w=W - MARGIN_WIDE - LIST_X - 56,
                    h=ROW_H,
                    text=item,
                    font_size=TYPE["lead"],
                    color="primary",
                )
            )
        return els
