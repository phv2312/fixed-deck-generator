from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text
from decks.models.chart import ChartSpec


class ChartSide(BaseModel):
    head: Text = Field(description="Side heading.")
    chart: ChartSpec = Field(description="Chart for this side.")
    note: Text | None = Field(default=None, description="Optional note under the chart.")


class TwoChartsSlide(BaseModel):
    type: Literal["twocharts"] = Field(
        default="twocharts",
        description=("Slide type discriminator. The value is always 'twocharts'."),
    )
    title: str = Field(description="Slide headline.")
    left: ChartSide = Field(description="Left-hand chart panel.")
    right: ChartSide = Field(description="Right-hand chart panel.")
