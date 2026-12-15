from typing import Literal

from pydantic import Field

from decks.builders.slides import SourcedSlide
from decks.models.base import Text
from decks.models.chart import ChartSpec


class ChartSlide(SourcedSlide):
    type: Literal["chart"] = Field(
        default="chart", description="Slide type discriminator. The value is always 'chart'."
    )
    chart: ChartSpec = Field(description="The chart: its type, categories and series.")
    readings: list[Text] = Field(
        default=[],
        max_length=3,
        description="Up to 3 readings of the chart, shown beside it. Empty gives a wide chart.",
    )
