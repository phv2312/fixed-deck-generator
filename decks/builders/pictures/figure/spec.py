from typing import Literal

from pydantic import Field

from decks.builders.slides import FramedSlide
from decks.models.base import Text


class FigureSlide(FramedSlide):
    type: Literal["figure"] = Field(
        default="figure", description="Slide type discriminator. The value is always 'figure'."
    )
    image: Text = Field(
        description="Path of the picture that create_diagram or create_mockup returned."
    )
    caption: Text | None = Field(
        default=None, description="One line under the picture that says how to read it."
    )
    source: Text | None = Field(default=None, description="Optional source line.")
