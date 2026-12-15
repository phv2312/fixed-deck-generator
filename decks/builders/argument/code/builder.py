from decks.builders.argument.code.spec import CodeSlide
from decks.builders.base import BaseBuilder
from decks.builders.common import mid_text
from decks.design import BODY_BOTTOM, BODY_TOP, GUTTER, LINE_HEIGHT, MARGIN, RADIUS, TYPE
from decks.models.elements import Element, Shape, Text

CODE_W = 700
BAR_H = 36


class CodeBuilder(BaseBuilder[CodeSlide]):
    TYPE = "code"
    DESCRIPTION = (
        "Use this slide to show a short piece of code, a command or a configuration of at most "
        "16 lines, with 1 to 4 notes that say what to notice."
    )
    SPEC = CodeSlide

    def build(self, spec: CodeSlide) -> list[Element]:
        body = BODY_BOTTOM - BODY_TOP
        lines = max(1, len(spec.code.split("\n")))
        size = max(TYPE["caption"], min(TYPE["lead"], (body - BAR_H - 32) / (lines * LINE_HEIGHT)))
        height = min(body, max(220, BAR_H + 32 + lines * size * LINE_HEIGHT))
        top = BODY_TOP + (body - height) / 2
        els = spec.frame()
        els.append(Shape(x=MARGIN, y=top, w=CODE_W, h=height, fill="ink", radius=RADIUS["md"]))
        if spec.language:
            els.append(
                mid_text(
                    x=MARGIN + 20,
                    y=top,
                    w=CODE_W - 40,
                    h=BAR_H,
                    text=spec.language,
                    font_size=TYPE["small"],
                    color="light",
                )
            )
        els.append(
            Text(
                x=MARGIN + 20,
                y=top + BAR_H + 8,
                w=CODE_W - 40,
                h=height - BAR_H - 24,
                text=spec.code,
                font_size=size,
                mono=True,
                color="bg",
            )
        )
        nx = MARGIN + CODE_W + GUTTER
        nw = MARGIN + 1152 - nx
        row = height / len(spec.notes)
        for i, note in enumerate(spec.notes):
            y = top + row * i
            els.append(Shape(x=nx, y=y + 8, w=40, h=40, shape="ellipse", fill="accent"))
            els.append(
                mid_text(
                    x=nx,
                    y=y + 8,
                    w=40,
                    h=40,
                    text=str(i + 1),
                    font_size=TYPE["body_l"],
                    bold=True,
                    color="bg",
                    align="center",
                )
            )
            els.append(
                Text(
                    x=nx + 56,
                    y=y + 8,
                    w=nw - 56,
                    h=row - 16,
                    text=note,
                    font_size=TYPE["lead"],
                    color="text",
                )
            )
        return els
