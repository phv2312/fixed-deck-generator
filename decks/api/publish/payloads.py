from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field

from decks.api.deck.payloads import BaseRevision
from decks.api.publish.models import DeckReadiness, Hold
from decks.models.holds import HoldCode
from decks.models.review import Publication


class HoldItem(BaseModel):
    """One thing that stops the publish."""

    id: str = Field(description="Hold id. A change of the slide gives a new one.")
    code: HoldCode = Field(description="Why the deck cannot be published.")
    kind: Literal["soft", "fixed"] = Field(description="The user can override a `soft` hold only.")
    slide_id: str | None = Field(description="The slide, or null for the whole deck.")
    reason: str = Field(description="What is wrong.")
    way_forward: str = Field(description="What removes the hold.")
    detail: str = Field(description="The errors or findings, or empty.")
    overridden: bool = Field(description="The user let it pass.")

    @classmethod
    def from_hold(cls, hold: Hold) -> Self:
        return cls(
            id=hold.id,
            code=hold.code,
            kind=hold.rule.kind,
            slide_id=hold.slide_id,
            reason=hold.rule.reason,
            way_forward=hold.rule.way_forward,
            detail=hold.detail,
            overridden=hold.overridden,
        )


class HoldsResponse(BaseModel):
    """What stops the publish of the current deck."""

    revision: int = Field(description="The deck revision that was looked at.")
    holds: list[HoldItem] = Field(description="The deck can be published when all are overridden.")

    @classmethod
    def from_readiness(cls, readiness: DeckReadiness) -> Self:
        holds = [HoldItem.from_hold(h) for h in readiness.holds]
        return cls(revision=readiness.revision, holds=holds)


class PublishCreate(BaseModel):
    """Request body to publish the deck."""

    model_config = ConfigDict(extra="forbid")

    revision: BaseRevision


class PublicationResponse(BaseModel):
    """The published deck. Its page has its own endpoint."""

    revision: int = Field(description="The deck revision that was published.")
    published_at: datetime = Field(description="When it was published.")

    @classmethod
    def from_publication(cls, publication: Publication) -> Self:
        return cls(revision=publication.revision, published_at=publication.published_at)
