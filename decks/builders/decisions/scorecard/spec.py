from typing import Literal

from pydantic import BaseModel, Field

from decks.models.base import Text


class Kpi(BaseModel):
    name: Text = Field(description="KPI name.")
    actual: Text = Field(description="Current value.")
    target: Text | None = Field(default=None, description="Target value.")
    trend: Literal["up", "flat", "down"] | None = Field(
        default=None, description="Trend direction indicator."
    )
    state: Text | None = Field(default=None, description="Optional status label, e.g. 'On track'.")
    unit: Text | None = Field(default=None, description="Unit suffix for the values.")


class ScorecardSlide(BaseModel):
    type: Literal["scorecard"] = Field(
        default="scorecard",
        description=("Slide type discriminator. The value is always 'scorecard'."),
    )
    title: str = Field(description="Slide headline.")
    kpis: list[Kpi] = Field(min_length=1, max_length=10, description="KPIs, between 1 and 10.")
