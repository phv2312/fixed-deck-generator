from decks.builders.base import BaseBuilder
from decks.builders.common import mid_text
from decks.builders.diagram.breakdown.spec import BreakdownSlide
from decks.design import BODY_H, BODY_TOP, MARGIN, RADIUS, RULE, TYPE
from decks.models.elements import Element, Line, Shape
from decks.text_metrics import TextMetrics

ROOT_X, ROOT_W = MARGIN, 240
BRANCH_X, BRANCH_W = 384, 380
LEAF_X, LEAF_W = 844, 372


class BreakdownBuilder(BaseBuilder[BreakdownSlide]):
    TYPE = "breakdown"
    DESCRIPTION = (
        "Use this slide to split a total into its drivers, and each driver into up to 3 parts. "
        "Use it for a cost, a latency or a cause tree. The values should add up."
    )
    SPEC = BreakdownSlide

    def build(self, spec: BreakdownSlide) -> list[Element]:
        rows = sum(max(1, len(b.parts)) for b in spec.branches)
        row_h = min(96.0, BODY_H / rows)
        top = BODY_TOP + (BODY_H - row_h * rows) / 2
        mid = top + row_h * rows / 2
        els = spec.frame()
        root_h = 150
        els.append(
            Shape(
                x=ROOT_X,
                y=mid - root_h / 2,
                w=ROOT_W,
                h=root_h,
                fill="primary",
                radius=RADIUS["md"],
            )
        )
        size = (
            TextMetrics()
            .fit_font_size(
                spec.total.value,
                TYPE["display"],
                (ROOT_W - 32, 72),
                TYPE["h3"],
                bold=True,
                snap=True,
            )
            .size
        )
        els.append(
            mid_text(
                x=ROOT_X + 16,
                y=mid - 66,
                w=ROOT_W - 32,
                h=72,
                text=spec.total.value,
                font_size=size,
                bold=True,
                color="bg",
            )
        )
        els.append(
            mid_text(
                x=ROOT_X + 16,
                y=mid + 8,
                w=ROOT_W - 32,
                h=48,
                text=spec.total.label,
                font_size=TYPE["body_l"],
                color="light",
            )
        )
        y = top
        for i, branch in enumerate(spec.branches):
            span = row_h * max(1, len(branch.parts))
            cy = y + span / 2
            bh = min(span - 8, 84)
            hot = i == spec.highlight
            els.append(
                Line(
                    x1=ROOT_X + ROOT_W,
                    y1=mid,
                    x2=BRANCH_X - 24,
                    y2=mid,
                    color="grid",
                    width=RULE["thin"],
                )
            )
            els.append(
                Line(
                    x1=BRANCH_X - 24,
                    y1=mid,
                    x2=BRANCH_X - 24,
                    y2=cy,
                    color="grid",
                    width=RULE["thin"],
                )
            )
            els.append(
                Line(x1=BRANCH_X - 24, y1=cy, x2=BRANCH_X, y2=cy, color="grid", width=RULE["thin"])
            )
            els.append(
                Shape(
                    x=BRANCH_X,
                    y=cy - bh / 2,
                    w=BRANCH_W,
                    h=bh,
                    fill="accent" if hot else "tint",
                    radius=RADIUS["md"],
                )
            )
            els.append(
                mid_text(
                    x=BRANCH_X + 16,
                    y=cy - bh / 2,
                    w=BRANCH_W - 150,
                    h=bh,
                    text=branch.label,
                    font_size=TYPE["lead"],
                    bold=True,
                    color="bg" if hot else "primary",
                )
            )
            els.append(
                mid_text(
                    x=BRANCH_X + BRANCH_W - 140,
                    y=cy - bh / 2,
                    w=124,
                    h=bh,
                    text=branch.value,
                    font_size=TYPE["h3"],
                    bold=True,
                    color="bg" if hot else "accent",
                    align="right",
                )
            )
            for j, part in enumerate(branch.parts):
                py = y + row_h * j
                pc = py + row_h / 2
                els.append(
                    Line(
                        x1=BRANCH_X + BRANCH_W,
                        y1=cy,
                        x2=LEAF_X - 24,
                        y2=cy,
                        color="grid",
                        width=RULE["hair"],
                    )
                )
                els.append(
                    Line(
                        x1=LEAF_X - 24,
                        y1=cy,
                        x2=LEAF_X - 24,
                        y2=pc,
                        color="grid",
                        width=RULE["hair"],
                    )
                )
                els.append(
                    Line(x1=LEAF_X - 24, y1=pc, x2=LEAF_X, y2=pc, color="grid", width=RULE["hair"])
                )
                els.append(
                    mid_text(
                        x=LEAF_X,
                        y=py,
                        w=LEAF_W - 110,
                        h=row_h,
                        text=part.label,
                        font_size=TYPE["body_l"],
                        color="text",
                    )
                )
                els.append(
                    mid_text(
                        x=LEAF_X + LEAF_W - 110,
                        y=py,
                        w=110,
                        h=row_h,
                        text=part.value,
                        font_size=TYPE["body_l"],
                        bold=True,
                        color="primary",
                        align="right",
                    )
                )
            y += span
        return els
