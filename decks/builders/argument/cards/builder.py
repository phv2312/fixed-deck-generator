from decks.builders.argument.cards.spec import CardsSlide
from decks.builders.base import BaseBuilder
from decks.builders.common import mid_text
from decks.design import BODY_BOTTOM, BODY_TOP, CONTENT_W, GUTTER, MARGIN, RADIUS, TYPE
from decks.models.elements import Element, Shape, Text
from decks.text_metrics import TextMetrics

MAX_H = 340  # a card that is taller than this has more air than text


class CardsBuilder(BaseBuilder[CardsSlide]):
    TYPE = "cards"
    DESCRIPTION = (
        "Use this slide for 2 to 6 parallel items such as causes, layers, principles or "
        "components. Each card has a heading, a sentence and an optional figure. One card can "
        "be highlighted."
    )
    SPEC = CardsSlide

    def build(self, spec: CardsSlide) -> list[Element]:
        n = len(spec.cards)
        cols = n if n <= 4 else 3
        rows = -(-n // cols)
        width = (CONTENT_W - GUTTER * (cols - 1)) / cols
        height = min(MAX_H, (BODY_BOTTOM - BODY_TOP - GUTTER * (rows - 1)) / rows)
        grid_top = BODY_TOP + (BODY_BOTTOM - BODY_TOP - height * rows - GUTTER * (rows - 1)) / 2
        metrics = TextMetrics()
        els = spec.frame()
        for i, card in enumerate(spec.cards):
            x = MARGIN + (width + GUTTER) * (i % cols)
            y = grid_top + (height + GUTTER) * (i // cols)
            hot = i == spec.highlight
            ink, quiet = ("bg", "bg") if hot else ("primary", "text")
            els.append(
                Shape(
                    x=x,
                    y=y,
                    w=width,
                    h=height,
                    fill="primary" if hot else "tint",
                    radius=RADIUS["md"],
                )
            )
            top = y + 20
            if card.value:
                size = metrics.fit_font_size(
                    card.value, TYPE["display"], (width - 40, 70), TYPE["h3"], bold=True, snap=True
                ).size
                els.append(
                    mid_text(
                        x=x + 20,
                        y=top,
                        w=width - 40,
                        h=70,
                        text=card.value,
                        font_size=size,
                        bold=True,
                        color="light" if hot else "accent",
                    )
                )
                top += 78
            els.append(
                mid_text(
                    x=x + 20,
                    y=top,
                    w=width - 40,
                    h=40,
                    text=card.heading,
                    font_size=TYPE["h3"] if cols <= 3 else TYPE["lead"],
                    bold=True,
                    color=ink,
                )
            )
            top += 48
            size = metrics.fit_font_size(
                card.text, TYPE["lead"], (width - 40, y + height - top - 16), TYPE["small"]
            ).size
            els.append(
                Text(
                    x=x + 20,
                    y=top,
                    w=width - 40,
                    h=y + height - top - 16,
                    text=card.text,
                    font_size=size,
                    color=quiet,
                )
            )
        return els
