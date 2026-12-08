from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text


class FigureSlide(BaseModel):
    type: Literal["figure"] = Field(
        default="figure", description="Slide type discriminator. The value is always 'figure'."
    )
    title: str = Field(description="Slide headline.")
    image: Text = Field(
        description="Image file path or URL. A missing file renders a labelled placeholder."
    )
    caption: Text | None = Field(default=None, description="Figure caption.")
    source: Text | None = Field(default=None, description="Optional source line.")
    bleed: bool = Field(
        default=False,
        description=(
            "If true, the picture fills the whole slide and the title sits in a dark band at the "
            "bottom, with the caption below it. The source is not shown."
        ),
    )
