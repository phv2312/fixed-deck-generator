from typing import Literal

from pydantic import BaseModel, Field

from decks.builders.slides import SourcedSlide
from decks.models.base import Text


class Proof(BaseModel):
    value: Text = Field(description="A short figure or fact, such as '+22 pts' or '3 of 4'.")
    label: Text = Field(description="What the value measures, in one short line.")


class ClaimSlide(SourcedSlide):
    type: Literal["claim"] = Field(
        default="claim", description="Slide type discriminator. The value is always 'claim'."
    )
    claim: Text = Field(
        description="The claim of the slide in one or two sentences, stated as a fact."
    )
    proofs: list[Proof] = Field(
        min_length=1, max_length=3, description="One to three figures that back the claim."
    )
