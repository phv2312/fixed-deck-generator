from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text, TextList


class Layer(BaseModel):
    name: Text = Field(description="Layer name.")
    elements: TextList = Field(default=[], description="Elements contained in the layer.")


class LayersSlide(BaseModel):
    type: Literal["layers"] = Field(
        default="layers", description="Slide type discriminator. The value is always 'layers'."
    )
    title: str = Field(description="Slide headline.")
    layers: list[Layer] = Field(
        min_length=1, max_length=7, description="Layers, between 1 and 7, top layer first."
    )
    highlight: int | list[int] | None = Field(
        default=None, description="0-based layer index, or list of indices, to emphasise."
    )
