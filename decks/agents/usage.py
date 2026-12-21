from collections.abc import Awaitable, Callable

from agents.exceptions import AgentsException
from agents.usage import Usage

from decks.models.usage import TokenUsage

# Called before each model call of a long operation. It raises when the token budget is used up.
type BudgetCheck = Callable[[], Awaitable[None]]
# Called around each slow step of a long operation, to tell that it is alive.
type Heartbeat = Callable[[], None]


def usage_of(usage: Usage) -> TokenUsage:
    """Convert the usage that the SDK counted for a run."""
    return TokenUsage(
        input=usage.input_tokens,
        cached_input=usage.input_tokens_details.cached_tokens,
        output=usage.output_tokens,
        requests=usage.requests,
    )


class UsageMeter:
    """The tokens that the model calls of one operation used, kept until the owner stores them.

    A run that a tool starts has its own SDK usage, so its owner adds it here.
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

    def add(self, usage: Usage) -> None:
        self._total = self._total.plus(usage_of(usage))

    def add_failed(self, error: Exception) -> None:
        """Add the tokens that a run used before it raised. A timeout leaves no count to add."""
        if isinstance(error, AgentsException) and error.run_data is not None:
            self.add(error.run_data.context_wrapper.usage)
