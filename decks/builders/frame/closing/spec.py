from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text


class ClosingSlide(BaseModel):
    type: Literal["closing"] = Field(
        default="closing", description="Slide type discriminator. The value is always 'closing'."
    )
    title: str = Field(description="The one thing the audience should do or decide next.")
    points: list[Text] = Field(
        min_length=1,
        max_length=4,
        description="Next steps or decisions. Each names an action and, if known, an owner.",
    )
    contact: Text | None = Field(
        default=None, description="Where to ask questions, such as a channel or an address."
    )
