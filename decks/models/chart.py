"""The data of one chart. A slide of kind ``exhibit`` or ``twocharts`` and a native chart element
share it, so a chart has one definition."""

from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from .base import Text, TextList
from .exceptions import ChartSeriesLengthError

ChartType = Literal[
    "column", "bar", "stacked", "hstacked", "bar100", "line", "doughnut", "waterfall"
]


class ChartSpec(BaseModel):
    """Type, categories and series of one chart."""

    type: ChartType = Field(description="Chart type to render.")
    categories: TextList = Field(description="Category labels along the value axis.")
    series: dict[str, list[float]] | list[float] = Field(
        description=(
            "A mapping of series name to values, or one unnamed list of values, one per category."
        )
    )
    unit: Text | None = Field(
        default=None, description="Unit suffix shown with the values, e.g. 'k€'."
    )
    labels: bool = Field(default=True, description="If true, the chart prints value labels.")
    highlight: int | None = Field(default=None, description="0-based category index to emphasise.")
    centre: Text | None = Field(default=None, description="Centre text for doughnut charts.")
    totals: list[int] | None = Field(
        default=None,
        description=(
            "Waterfall only: indices of the total bars. A value of 0 uses the running sum. "
            "Any other value sets the total to that value."
        ),
    )

    def named_series(self) -> dict[str, list[float]]:
        return self.series if isinstance(self.series, dict) else {"": self.series}

    @model_validator(mode="after")
    def _check(self) -> Self:
        for k, v in self.named_series().items():
            if len(v) != len(self.categories):
                raise ChartSeriesLengthError(k, len(self.categories))
        return self
