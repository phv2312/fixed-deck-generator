from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from decks.builders.body.exceptions import PanelsColumnsLimitError, PanelsIconsMinimumError
from decks.models.base import Text, TextList


class Panel(BaseModel):
    head: Text = Field(description="Panel heading.")
    items: TextList = Field(default=[], description="Bullet items in the panel.")
    icon: Text | None = Field(default=None, description="Optional icon name.")
    text: Text | None = Field(
        default=None, description="Optional supporting text. The icons style shows it, not items."
    )


class PanelsSlide(BaseModel):
    type: Literal["panels"] = Field(
        default="panels", description="Slide type discriminator. The value is always 'panels'."
    )
    title: str = Field(description="Slide headline.")
    panels: list[Panel] = Field(
        min_length=1,
        max_length=8,
        description="Panels. The columns style takes 1 to 4. The icons style takes 2 to 8.",
    )
    highlight: int | None = Field(
        default=None, description="0-based index of the panel to emphasise. Columns style only."
    )
    style: Literal["columns", "icons"] = Field(
        default="columns",
        description=(
            "'columns' for panels with bullet lists, or 'icons' for a grid of icon, heading and "
            "text."
        ),
    )
    banner: Text | None = Field(
        default=None, description="Optional banner text across the bottom. Icons style only."
    )

    @model_validator(mode="after")
    def _check(self) -> Self:
        count = len(self.panels)
        if self.style == "columns" and count > 4:
            raise PanelsColumnsLimitError(count)
        if self.style == "icons" and count < 2:
            raise PanelsIconsMinimumError(count)
        return self
