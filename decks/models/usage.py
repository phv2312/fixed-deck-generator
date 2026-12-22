from datetime import UTC, datetime

from pydantic import BaseModel, Field

from decks import limits


class TokenUsage(BaseModel, frozen=True):
    """Tokens that model calls used. ``cached_input`` is a part of ``input``, not an addition."""

    input: int = 0
    cached_input: int = 0
    output: int = 0
    requests: int = 0

    @property
    def total(self) -> int:
        """The tokens that count against a budget: what the model did not read from its cache."""
        return self.input - self.cached_input + self.output

    def plus(self, other: "TokenUsage") -> "TokenUsage":
        return TokenUsage(
            input=self.input + other.input,
            cached_input=self.cached_input + other.cached_input,
            output=self.output + other.output,
            requests=self.requests + other.requests,
        )


class ProjectUsage(BaseModel, frozen=True):
    """The tokens that a project used, and the most that it may use."""

    budget: int = Field(default=limits.TOKEN_BUDGET.value, gt=0)
    used: TokenUsage = Field(default_factory=TokenUsage)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(tz=UTC))

    @property
    def remaining(self) -> int:
        return max(self.budget - self.used.total, 0)

    @property
    def percent(self) -> float:
        """Share of the budget that is used, from 0 to 100."""
        return min(self.used.total / self.budget * 100, 100.0)

    @property
    def exceeded(self) -> bool:
        return self.used.total >= self.budget

    def with_added(self, usage: TokenUsage) -> "ProjectUsage":
        return self.model_copy(
            update={"used": self.used.plus(usage), "updated_at": datetime.now(tz=UTC)}
        )

    def with_budget(self, budget: int) -> "ProjectUsage":
        return self.model_copy(update={"budget": budget, "updated_at": datetime.now(tz=UTC)})
