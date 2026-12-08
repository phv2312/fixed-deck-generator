from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text


class Callout(BaseModel):
    x: float = Field(
        ge=0, le=1, description="Horizontal position inside the picture, 0 (left) to 1 (right)."
    )
    y: float = Field(
        ge=0, le=1, description="Vertical position inside the picture, 0 (top) to 1 (bottom)."
    )
    text: Text = Field(description="Callout text.")


class ScreenshotSlide(BaseModel):
    type: Literal["screenshot"] = Field(
        default="screenshot",
        description=("Slide type discriminator. The value is always 'screenshot'."),
    )
    title: str = Field(description="Slide headline.")
    image: Text = Field(
        description="Image file path or URL. A missing file renders a labelled placeholder."
    )
    callouts: list[Callout] = Field(default=[], max_length=8, description="Callouts, at most 8.")
