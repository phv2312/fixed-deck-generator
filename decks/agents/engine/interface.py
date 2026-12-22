from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, ClassVar

from agents import Agent
from agents.items import TResponseInputItem
from agents.memory import Session

from decks.agents.engine.contract import ToolCall, TurnStep, TurnStream
from decks.models.usage import TokenUsage
from decks.settings import AgentBackend

__all__ = ["AgentEngine", "Answer", "ToolCall", "TurnStep", "TurnStream"]

if TYPE_CHECKING:
    from decks.agents.context import ProjectContext


@dataclass(frozen=True)
class Answer:
    """What one call of an agent without tools returned."""

    output: Any  # the text of the reply, or an instance of ``Agent.output_type``
    usage: TokenUsage
    history: list[TResponseInputItem]  # the input and the reply, to ask again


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
