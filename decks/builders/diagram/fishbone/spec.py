from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text, TextList


class Category(BaseModel):
    label: Text = Field(description="Cause category label.")
    causes: TextList = Field(
        default=[], max_length=5, description="Causes in this category, at most 5."
    )


class FishboneSlide(BaseModel):
    type: Literal["fishbone"] = Field(
        default="fishbone", description="Slide type discriminator. The value is always 'fishbone'."
    )
    title: str = Field(description="Slide headline.")
    effect: Text = Field(description="The effect or problem to analyse.")
    categories: list[Category] = Field(
        min_length=3, max_length=6, description="Cause categories, between 3 and 6."
    )
