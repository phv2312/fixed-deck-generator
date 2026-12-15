from decks.builders.base import BaseBuilder
from decks.builders.common import mid_text, trapezoid
from decks.builders.diagram.funnel.spec import FunnelSlide
from decks.design import BODY_H, BODY_TOP, RULE, TYPE
from decks.models.elements import Element, Line, Polygon

XC, W0, W1, TX = 320, 500, 220, 640


def number(value: str) -> float | None:
    try:
        return float(value.replace(",", "").replace("'", "").replace("%", "").strip())
    except ValueError:
        return None


class FunnelBuilder(BaseBuilder[FunnelSlide]):
    TYPE = "funnel"
    DESCRIPTION = (
        "Use this slide to show how a count narrows through 2 to 6 stages. Each stage has a value "
        "and a note on why items drop. The share kept from the previous stage is computed."
    )
    SPEC = FunnelSlide

    def build(self, spec: FunnelSlide) -> list[Element]:
        n = len(spec.stages)
        hot = n - 1 if spec.highlight is None else spec.highlight
        gap = 4
        height = (BODY_H - gap * (n - 1)) / n
        els = spec.frame()
        for i, stage in enumerate(spec.stages):
            y0 = BODY_TOP + (height + gap) * i
            w0 = W0 + (W1 - W0) * (y0 - BODY_TOP) / BODY_H
            w1 = W0 + (W1 - W0) * (y0 + height - BODY_TOP) / BODY_H
            els.append(
                Polygon(
                    points=trapezoid(XC, y0, y0 + height, w0, w1),
                    fill="primary" if i == hot else "tint",
                )
            )
            els.append(
                mid_text(
                    x=XC - w1 / 2 + 6,
                    y=y0,
                    w=w1 - 12,
                    h=height,
                    text=f"{stage.value}  {stage.label}",
                    font_size=TYPE["body"],
                    bold=True,
                    color="bg" if i == hot else "primary",
                    align="center",
                )
            )
            cy = y0 + height / 2
            els.append(
                Line(
                    x1=XC + (w0 + w1) / 4 + 10,
                    y1=cy,
                    x2=TX - 12,
                    y2=cy,
                    color="grid",
                    width=RULE["hair"],
                    dash=True,
                )
            )
            lines = [stage.note] if stage.note else []
            a = number(stage.value)
            b = number(spec.stages[i - 1].value) if i else None
            if a is not None and b:
                lines.append(f"{a / b * 100:.0f}% of the previous stage")
            if lines:
                els.append(
                    mid_text(
                        x=TX,
                        y=cy - 30,
                        w=1216 - TX,
                        h=60,
                        text="\n".join(lines),
                        font_size=TYPE["body_l"],
                    )
                )
        return els
