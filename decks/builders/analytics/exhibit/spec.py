from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text, TextList
from decks.models.chart import ChartSpec


class ExhibitSlide(BaseModel):
    type: Literal["exhibit"] = Field(
        default="exhibit", description="Slide type discriminator. The value is always 'exhibit'."
    )
    title: str = Field(description="Slide headline.")
    chart: ChartSpec = Field(description="Chart configuration for the exhibit.")
    takeaway: Text | None = Field(
        default=None,
        description=(
            "Takeaway text. Omit takeaway, so_what and figure to get a bare full-width chart."
        ),
    )
    so_what: TextList = Field(
        default=[], description="Optional 'so what' bullets shown beside the chart."
    )
    figure: Text | None = Field(default=None, description="Optional figure label for the exhibit.")
    source: Text | None = Field(
        default=None, description="Source line shown at the bottom of the slide."
    )
    note: Text | None = Field(default=None, description="Additional footnote text.")
