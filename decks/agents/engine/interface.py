"""What the application needs from a backend that runs agents.

An agent is an ``Agent`` of the OpenAI Agents SDK, and a conversation is a list of its input
items, as ``chat.json`` holds them. Every backend reads and writes these two shapes.
"""

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, ClassVar

from agents import Agent
from agents.items import TResponseInputItem
from agents.memory import Session

from decks.agents.models import StreamEvent
from decks.models.usage import TokenUsage
from decks.settings import AgentBackend

if TYPE_CHECKING:
    from decks.agents.context import ProjectContext


@dataclass(frozen=True)
class Answer:
    """What one call of an agent without tools returned."""

    output: Any  # the text of the reply, or an instance of ``Agent.output_type``
    usage: TokenUsage
    history: list[TResponseInputItem]  # the input and the reply, to ask again


@dataclass(frozen=True)
class ToolCall:
    call_id: str
    name: str
    arguments: str


@dataclass(frozen=True)
class TurnStep:
    """One thing that happened in a turn: an event for the client, a finished call, or both."""

    event: StreamEvent | None = None
    finished: ToolCall | None = None


class TurnStream(ABC):
    """A turn that runs. Read ``steps`` to its end, or ``cancel`` it."""

    @abstractmethod
    def steps(self) -> AsyncIterator[TurnStep]:
        """What happens in the turn, in order."""

    @property
    @abstractmethod
    def usage(self) -> TokenUsage:
        """The tokens of the turn so far."""

    @property
    @abstractmethod
    def reply(self) -> str:
        """The text of the last answer. Empty while the turn runs."""

    @abstractmethod
    async def cancel(self) -> None:
        """Stop the turn and wait until it stopped. It does nothing when the turn is complete."""


class AgentEngine(ABC):
    KEY: ClassVar[AgentBackend]

    @property
    @abstractmethod
    def history_limit(self) -> int | None:
        """The newest session items that a turn loads. ``None``: all of them."""

    @property
    @abstractmethod
    def prompt_cache_seconds(self) -> float:
        """How long a cached prompt stays after its last use. 0: no run waits to fill a cache."""

    @abstractmethod
    async def ask(self, agent: Agent[None], items: str | list[TResponseInputItem]) -> Answer:
        """One answer of an agent without tools.

        Raise ``ModelRunError`` when the run fails. When the model service fails, raise
        ``ModelUnavailableError`` or the error of its client.
        """

    @abstractmethod
    def stream(
        self,
        agent: Agent["ProjectContext"],
        turn: list[TResponseInputItem],
        *,
        context: "ProjectContext",
        session: Session,
        max_turns: int,
    ) -> TurnStream:
        """Run one turn of ``agent`` with its tools, and keep it in ``session``."""
