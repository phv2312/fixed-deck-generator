from typing import Self

from pydantic import BaseModel, ConfigDict, Field

from decks.limits import MAX_TOKEN_BUDGET
from decks.models.usage import ProjectUsage


class BudgetUpdate(BaseModel):
    """Request body to change the token budget of a project."""

    model_config = ConfigDict(extra="forbid")

    budget: int = Field(
        gt=0,
        le=MAX_TOKEN_BUDGET.value,
        description="Tokens that the project may use. Input read from the cache does not count.",
    )


class UsageResponse(BaseModel):
    """The tokens that a project used, and its budget."""

    budget: int = Field(
        description="Tokens that the project may use. Input read from the cache does not count."
    )
    input: int = Field(description="Input tokens used.")
    cached_input: int = Field(description="A part of `input` that the model read from its cache.")
    output: int = Field(description="Output tokens used.")
    total: int = Field(
        description="Tokens that count: `input` minus `cached_input`, plus `output`."
    )
    remaining: int = Field(description="Tokens left. 0 when the budget is used up.")
    percent: float = Field(description="Share of the budget that is used, from 0 to 100.")
    exceeded: bool = Field(description="True when the project cannot start new AI work.")

    @classmethod
    def from_usage(cls, usage: ProjectUsage) -> Self:
        used = usage.used
        return cls(
            budget=usage.budget,
            input=used.input,
            cached_input=used.cached_input,
            output=used.output,
            total=used.total,
            remaining=usage.remaining,
            percent=usage.percent,
            exceeded=usage.exceeded,
        )
