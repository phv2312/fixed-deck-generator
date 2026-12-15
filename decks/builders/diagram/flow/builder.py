from decks.builders.base import BaseBuilder
from decks.builders.common import mid_text
from decks.builders.diagram.flow.spec import FlowSlide
from decks.design import BODY_H, BODY_TOP, CONTENT_W, MARGIN, RADIUS, RULE, TYPE
from decks.models.elements import Element, Line, Shape, Text
from decks.text_metrics import TextMetrics

GAP = 40
FULL_H = 310  # with a metric on a step; a flow without metrics is shorter
SHORT_H = 260
LOOP_H = 80  # the room under the cards for the loop arrow


class FlowBuilder(BaseBuilder[FlowSlide]):
    TYPE = "flow"
    DESCRIPTION = (
        "Use this slide for a process or a pipeline of 3 to 6 ordered steps, each with a detail "
        "and an optional metric. One step can be highlighted and a loop arrow can return to the "
        "start. For a free-form diagram use figure."
    )
    SPEC = FlowSlide

    def build(self, spec: FlowSlide) -> list[Element]:
        n = len(spec.steps)
        height = FULL_H if any(step.metric for step in spec.steps) else SHORT_H
        top = BODY_TOP + (BODY_H - height - (LOOP_H if spec.loop else 0)) / 2
        width = (CONTENT_W - GAP * (n - 1)) / n
        metrics = TextMetrics()
        room = height - 112 - (56 if any(step.metric for step in spec.steps) else 16)
        size = min(
            metrics.fit_font_size(step.detail, TYPE["lead"], (width - 32, room), TYPE["small"]).size
            for step in spec.steps
        )
        els = spec.frame()
        for i, step in enumerate(spec.steps):
            x = MARGIN + (width + GAP) * i
            hot = i == spec.highlight
            els.append(
                Shape(
                    x=x,
                    y=top,
                    w=width,
                    h=height,
                    fill="primary" if hot else "tint",
                    radius=RADIUS["md"],
                )
            )
            els.append(
                mid_text(
                    x=x + 16,
                    y=top + 12,
                    w=40,
                    h=40,
                    text=str(i + 1),
                    font_size=TYPE["h3"],
                    bold=True,
                    color="light" if hot else "accent",
                )
            )
            els.append(
                mid_text(
                    x=x + 16,
                    y=top + 56,
                    w=width - 32,
                    h=40,
                    text=step.label,
                    font_size=TYPE["lead"],
                    bold=True,
                    color="bg" if hot else "primary",
                )
            )
            els.append(
                Text(
                    x=x + 16,
                    y=top + 100,
                    w=width - 32,
                    h=room,
                    text=step.detail,
                    font_size=size,
                    color="bg" if hot else "text",
                )
            )
            if step.metric:
                els.append(
                    mid_text(
                        x=x + 16,
                        y=top + height - 56,
                        w=width - 32,
                        h=44,
                        text=step.metric,
                        font_size=TYPE["h3"],
                        bold=True,
                        color="light" if hot else "accent",
                    )
                )
            if i < n - 1:
                els.append(
                    Line(
                        x1=x + width + 6,
                        y1=top + height / 2,
                        x2=x + width + GAP - 6,
                        y2=top + height / 2,
                        color="accent",
                        width=RULE["thick"],
                        arrow=True,
                    )
                )
        if spec.loop:
            els += self._loop(spec.loop, width, n, top, height)
        return els

    def _loop(self, label: str, width: float, n: int, top: float, height: float) -> list[Element]:
        bottom = top + height
        low = bottom + 44
        x_first = MARGIN + width / 2
        x_last = MARGIN + (width + GAP) * (n - 1) + width / 2
        return [
            Line(x1=x_last, y1=bottom, x2=x_last, y2=low, color="muted", width=RULE["thin"]),
            Line(x1=x_last, y1=low, x2=x_first, y2=low, color="muted", width=RULE["thin"]),
            Line(
                x1=x_first,
                y1=low,
                x2=x_first,
                y2=bottom + 4,
                color="muted",
                width=RULE["thin"],
                arrow=True,
            ),
            mid_text(
                x=x_first,
                y=low - 36,
                w=x_last - x_first,
                h=30,
                text=label,
                font_size=TYPE["body"],
                color="muted",
                align="center",
            ),
        ]
