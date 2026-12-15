from decks.builders.argument.claim.spec import ClaimSlide
from decks.builders.base import BaseBuilder
from decks.builders.common import mid_text
from decks.design import BODY_BOTTOM, BODY_TOP, CONTENT_W, GUTTER, MARGIN, RADIUS, TYPE
from decks.models.elements import Element, Shape, Text
from decks.text_metrics import TextMetrics

CLAIM_H = 120
CARD_TOP = BODY_TOP + CLAIM_H + 32


class ClaimBuilder(BaseBuilder[ClaimSlide]):
    TYPE = "claim"
    DESCRIPTION = (
        "Use this slide to state one claim and back it with 1 to 3 large figures. The claim is "
        "the lead; each figure is the proof."
    )
    SPEC = ClaimSlide

    def build(self, spec: ClaimSlide) -> list[Element]:
        metrics = TextMetrics()
        els = spec.frame()
        size = metrics.fit_font_size(
            spec.claim, TYPE["h2"], (CONTENT_W - 28, CLAIM_H), TYPE["lead"], bold=True, snap=True
        ).size
        els.append(Shape(x=MARGIN, y=BODY_TOP, w=6, h=CLAIM_H, fill="accent"))
        els.append(
            mid_text(
                x=MARGIN + 28,
                y=BODY_TOP,
                w=CONTENT_W - 28,
                h=CLAIM_H,
                text=spec.claim,
                font_size=size,
                bold=True,
                color="primary",
            )
        )
        n = len(spec.proofs)
        width = (CONTENT_W - GUTTER * (n - 1)) / n
        height = BODY_BOTTOM - CARD_TOP
        for i, proof in enumerate(spec.proofs):
            x = MARGIN + (width + GUTTER) * i
            value = metrics.fit_font_size(
                proof.value, TYPE["hero"], (width - 48, 120), TYPE["h2"], bold=True, snap=True
            ).size
            els.append(Shape(x=x, y=CARD_TOP, w=width, h=height, fill="tint", radius=RADIUS["md"]))
            els.append(
                mid_text(
                    x=x + 24,
                    y=CARD_TOP + 24,
                    w=width - 48,
                    h=120,
                    text=proof.value,
                    font_size=value,
                    bold=True,
                    color="accent",
                )
            )
            els.append(
                Text(
                    x=x + 24,
                    y=CARD_TOP + 152,
                    w=width - 48,
                    h=height - 176,
                    text=proof.label,
                    font_size=TYPE["lead"],
                    color="text",
                )
            )
        return els
