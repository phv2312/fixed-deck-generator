from decks.builders.base import BaseBuilder
from decks.builders.common import mid_text
from decks.builders.diagram.matrix.spec import MatrixSlide
from decks.design import BODY_BOTTOM, BODY_TOP, MARGIN, RADIUS, RULE, TYPE, W
from decks.models.elements import Element, Line, Shape

PX = MARGIN + 150
PW = W - MARGIN - PX
PY = BODY_TOP + 4
PH = BODY_BOTTOM - BODY_TOP - 40
DOT = 26


class MatrixBuilder(BaseBuilder[MatrixSlide]):
    TYPE = "matrix"
    DESCRIPTION = (
        "Use this slide to place 2 to 8 items on two axes, such as effort against impact. It "
        "shows where each item falls. One item can be highlighted, and the quadrants can be named."
    )
    SPEC = MatrixSlide

    def build(self, spec: MatrixSlide) -> list[Element]:
        els = spec.frame()
        els.append(Shape(x=PX, y=PY, w=PW, h=PH, fill="tint", radius=RADIUS["md"]))
        els.append(
            Line(
                x1=PX + PW / 2, y1=PY, x2=PX + PW / 2, y2=PY + PH, color="grid", width=RULE["thin"]
            )
        )
        els.append(
            Line(
                x1=PX, y1=PY + PH / 2, x2=PX + PW, y2=PY + PH / 2, color="grid", width=RULE["thin"]
            )
        )
        for i, name in enumerate(spec.quadrants or []):
            els.append(
                mid_text(
                    x=PX + (i % 2) * PW / 2 + 12,
                    y=PY + (i // 2) * PH / 2 + 8,
                    w=PW / 2 - 24,
                    h=28,
                    text=name,
                    font_size=TYPE["body"],
                    color="muted",
                    align="left" if i % 2 == 0 else "right",
                )
            )
        els += self._axes(spec)
        for i, item in enumerate(spec.items):
            cx = PX + item.x / 10 * PW
            cy = PY + PH - item.y / 10 * PH
            hot = i == spec.highlight
            d = DOT * (1.4 if hot else 1)
            els.append(
                Shape(
                    x=cx - d / 2,
                    y=cy - d / 2,
                    w=d,
                    h=d,
                    shape="ellipse",
                    fill="accent" if hot else "primary",
                )
            )
            right = cx < PX + PW * 0.75
            els.append(
                mid_text(
                    x=cx + d / 2 + 6 if right else cx - d / 2 - 206,
                    y=cy - 16,
                    w=200,
                    h=32,
                    text=item.label,
                    font_size=TYPE["body_l"],
                    bold=hot,
                    color="primary",
                    align="left" if right else "right",
                )
            )
        return els

    def _axes(self, spec: MatrixSlide) -> list[Element]:
        base = PY + PH + 6
        return [
            mid_text(
                x=PX,
                y=base,
                w=PW,
                h=28,
                text=f"{spec.x_axis.label} →",
                font_size=TYPE["body_l"],
                bold=True,
                color="primary",
                align="center",
            ),
            mid_text(
                x=PX,
                y=base,
                w=200,
                h=28,
                text=spec.x_axis.low,
                font_size=TYPE["body"],
                color="muted",
            ),
            mid_text(
                x=PX + PW - 200,
                y=base,
                w=200,
                h=28,
                text=spec.x_axis.high,
                font_size=TYPE["body"],
                color="muted",
                align="right",
            ),
            mid_text(
                x=MARGIN,
                y=PY + PH / 2 - 30,
                w=PX - MARGIN - 10,
                h=30,
                text=f"{spec.y_axis.label} ↑",
                font_size=TYPE["body_l"],
                bold=True,
                color="primary",
                align="right",
            ),
            mid_text(
                x=MARGIN,
                y=PY,
                w=PX - MARGIN - 10,
                h=28,
                text=spec.y_axis.high,
                font_size=TYPE["body"],
                color="muted",
                align="right",
            ),
            mid_text(
                x=MARGIN,
                y=PY + PH - 28,
                w=PX - MARGIN - 10,
                h=28,
                text=spec.y_axis.low,
                font_size=TYPE["body"],
                color="muted",
                align="right",
            ),
        ]
