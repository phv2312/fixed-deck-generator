from decks.builders.argument.compare.spec import CompareSlide, Side
from decks.builders.base import BaseBuilder
from decks.builders.common import mid_text
from decks.design import BODY_BOTTOM, BODY_TOP, MARGIN, RADIUS, RULE, TYPE, W
from decks.models.elements import Element, Line, Shape
from decks.text_metrics import TextMetrics

MID = 96  # the gap that holds the arrow or the 'vs'
HEAD_H = 56


class CompareBuilder(BaseBuilder[CompareSlide]):
    TYPE = "compare"
    DESCRIPTION = (
        "Use this slide to set two things against each other: two options, or a before and an "
        "after. Each side has a heading and 2 to 5 facts on the same aspects. One side can be "
        "filled with colour."
    )
    SPEC = CompareSlide

    def build(self, spec: CompareSlide) -> list[Element]:
        width = (W - 2 * MARGIN - MID) / 2
        winner = spec.winner or ("right" if spec.style == "shift" else None)
        els = spec.frame()
        els += self._side(spec.left, MARGIN, width, hot=winner == "left")
        els += self._side(spec.right, MARGIN + width + MID, width, hot=winner == "right")
        cx, cy = MARGIN + width + MID / 2, BODY_TOP + (BODY_BOTTOM - BODY_TOP) / 2
        if spec.style == "shift":
            els.append(
                Line(x1=cx - 30, y1=cy, x2=cx + 30, y2=cy, color="accent", width=4, arrow=True)
            )
        else:
            els.append(
                mid_text(
                    x=cx - MID / 2,
                    y=cy - 20,
                    w=MID,
                    h=40,
                    text="vs",
                    font_size=TYPE["lead"],
                    bold=True,
                    color="muted",
                    align="center",
                )
            )
        return els

    def _side(self, side: Side, x: float, width: float, *, hot: bool) -> list[Element]:
        height = BODY_BOTTOM - BODY_TOP
        row = (height - HEAD_H - 24) / len(side.points)
        ink = "bg" if hot else "text"
        els: list[Element] = [
            Shape(
                x=x,
                y=BODY_TOP,
                w=width,
                h=height,
                fill="primary" if hot else "tint",
                radius=RADIUS["md"],
            ),
            mid_text(
                x=x + 24,
                y=BODY_TOP + 8,
                w=width - 48,
                h=HEAD_H,
                text=side.heading,
                font_size=TYPE["h3"],
                bold=True,
                color="bg" if hot else "primary",
            ),
        ]
        metrics = TextMetrics()
        for i, point in enumerate(side.points):
            y = BODY_TOP + HEAD_H + 24 + row * i
            size = metrics.fit_font_size(
                point, TYPE["lead"], (width - 48, row - 8), TYPE["small"]
            ).size
            els.append(
                Line(
                    x1=x + 24,
                    y1=y,
                    x2=x + width - 24,
                    y2=y,
                    color="light" if hot else "grid",
                    width=RULE["hair"],
                )
            )
            els.append(
                mid_text(x=x + 24, y=y, w=width - 48, h=row, text=point, font_size=size, color=ink)
            )
        return els
