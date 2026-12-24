from collections.abc import Awaitable, Callable

from pydantic_ai.usage import RunUsage

from decks.agents.exceptions import ModelRunError
from decks.models.usage import TokenUsage

# Called before each model call of a long operation. It raises when the token budget is used up.
type BudgetCheck = Callable[[], Awaitable[None]]


class RunTokens:
    """Convert the usage that Pydantic AI counts."""

    @staticmethod
    def of(usage: RunUsage) -> TokenUsage:
        return TokenUsage(
            input=usage.input_tokens,
            cached_input=usage.cache_read_tokens,
            output=usage.output_tokens,
            requests=usage.requests,
        )

    @staticmethod
    def of_request(input_tokens: int, cached_tokens: int, output_tokens: int) -> TokenUsage:
        return TokenUsage(
            input=input_tokens, cached_input=cached_tokens, output=output_tokens, requests=1
        )


class UsageMeter:
    """The tokens that the model calls of one operation used, kept until the owner stores them.

    A run that a tool starts has its own usage, so its owner adds it here.
    """

    def __init__(self) -> None:
        self._total = TokenUsage()

    @property
    def total(self) -> TokenUsage:
        return self._total

    def take(self) -> TokenUsage:
        """The tokens so far. The meter starts again from zero."""
        total, self._total = self._total, TokenUsage()
        return total

    def add(self, usage: TokenUsage) -> None:
        self._total = self._total.plus(usage)

    def add_failed(self, error: Exception) -> None:
        """Add the tokens that a run used before it raised. A timeout leaves no count to add."""
        if isinstance(error, ModelRunError):
            self.add(error.usage)
