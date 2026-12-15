from decks.builders.base import BaseBuilder
from decks.builders.common import mid_text, source_line
from decks.builders.pictures.figure.spec import FigureSlide
from decks.builders.pictures.image import pic
from decks.design import BODY_BOTTOM, BODY_TOP, CAPTION_H, CONTENT_W, MARGIN, TYPE
from decks.models.elements import Element


class FigureBuilder(BaseBuilder[FigureSlide]):
    TYPE = "figure"
    DESCRIPTION = (
        "Use this slide for one picture made by create_diagram or create_mockup: an architecture, "
        "a topology, a free-form diagram or a screen mockup. The picture carries its own labels. "
        "Use a diagram kind when the structure is a flow, a matrix, a funnel or a breakdown."
    )
    SPEC = FigureSlide

    def build(self, spec: FigureSlide) -> list[Element]:
        caption_h = CAPTION_H if spec.caption else 0
        els = spec.frame()
        els += pic(
            spec.image, MARGIN, BODY_TOP, CONTENT_W, BODY_BOTTOM - BODY_TOP - caption_h, "contain"
        )
        if spec.caption:
            els.append(
                mid_text(
                    x=MARGIN,
                    y=BODY_BOTTOM - CAPTION_H,
                    w=CONTENT_W,
                    h=CAPTION_H,
                    text=spec.caption,
                    font_size=TYPE["body"],
                    italic=True,
                    color="primary",
                    align="center",
                )
            )
        if spec.source:
            els.append(source_line(spec.source))
        return els
