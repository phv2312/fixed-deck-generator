from datetime import UTC, datetime
from typing import ClassVar

from decks.api.publish.payloads import HoldItem, HoldsResponse, PublicationResponse
from decks.models.holds import HOLD_RULES, HoldCode


class PublishExamples:
    HOLDS: ClassVar[HoldsResponse] = HoldsResponse(
        revision=7,
        holds=[
            HoldItem(
                id="3f2a9c0d1b4e5f60",
                code=HoldCode.NO_VERDICT,
                kind=HOLD_RULES[HoldCode.NO_VERDICT].kind,
                slide_id="p2",
                reason=HOLD_RULES[HoldCode.NO_VERDICT].reason,
                way_forward=HOLD_RULES[HoldCode.NO_VERDICT].way_forward,
                detail="",
                overridden=False,
            )
        ],
    )
    PUBLICATION: ClassVar[PublicationResponse] = PublicationResponse(
        revision=7, published_at=datetime(2026, 1, 15, 9, 30, tzinfo=UTC)
    )
