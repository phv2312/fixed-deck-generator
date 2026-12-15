from decks.builders.argument.decision.spec import DecisionSlide
from decks.builders.base import BaseBuilder
from decks.builders.common import mid_text
from decks.design import (
    BODY_BOTTOM,
    BODY_TOP,
    CONTENT_W,
    GUTTER,
    MARGIN,
    RADIUS,
    RULE,
    TYPE,
)
from decks.models.elements import Element, Line, Shape, Text
from decks.text_metrics import TextMetrics

HEAD_H = 48
SUMMARY_H = 72


class DecisionBuilder(BaseBuilder[DecisionSlide]):
    TYPE = "decision"
    DESCRIPTION = (
        "Use this slide to choose between 2 to 4 options. Each option shows a summary, its "
        "reasons for and its costs. The recommended option has a coloured header."
    )
    SPEC = DecisionSlide

    def build(self, spec: DecisionSlide) -> list[Element]:
        n = len(spec.options)
        width = (CONTENT_W - GUTTER * (n - 1)) / n
        height = BODY_BOTTOM - BODY_TOP
        metrics = TextMetrics()
        els = spec.frame()
        for i, option in enumerate(spec.options):
            x = MARGIN + (width + GUTTER) * i
            hot = i == spec.recommended
            els.append(Shape(x=x, y=BODY_TOP, w=width, h=height, fill="tint", radius=RADIUS["md"]))
            els.append(
                Shape(
                    x=x,
                    y=BODY_TOP,
                    w=width,
                    h=HEAD_H,
                    fill="accent" if hot else "primary",
                    radius=RADIUS["md"],
                )
            )
            els.append(
                mid_text(
                    x=x + 16,
                    y=BODY_TOP,
                    w=width - 32,
                    h=HEAD_H,
                    text=option.name + ("  ✓" if hot else ""),
                    font_size=TYPE["body_l"],
                    bold=True,
                    color="bg",
                )
            )
            els.append(
                Text(
                    x=x + 16,
                    y=BODY_TOP + HEAD_H + 8,
                    w=width - 32,
                    h=SUMMARY_H,
                    text=option.summary,
                    font_size=TYPE["body"],
                    color="muted",
                )
            )
            y = BODY_TOP + HEAD_H + SUMMARY_H + 16
            room = (BODY_BOTTOM - y - 16) / 2
            for mark, items in (("+", option.pros), ("−", option.cons)):
                text = "\n".join(f"{mark} {item}" for item in items)
                size = metrics.fit_font_size(
                    text, TYPE["body_l"], (width - 32, room - 8), TYPE["small"]
                ).size
                els.append(
                    Line(
                        x1=x + 16,
                        y1=y,
                        x2=x + width - 16,
                        y2=y,
                        color="grid",
                        width=RULE["hair"],
                    )
                )
                els.append(
                    Text(
                        x=x + 16,
                        y=y + 8,
                        w=width - 32,
                        h=room - 8,
                        text=text,
                        font_size=size,
                        color="text",
                    )
                )
                y += room
        return els
