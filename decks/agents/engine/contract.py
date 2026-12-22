from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from inspect import getdoc
from typing import Any, Self

from pydantic import BaseModel

from decks.agents.models import StreamEvent
from decks.models.chat import Item, Session
from decks.models.usage import TokenUsage


@dataclass(frozen=True)
class ToolInvocation[ContextT]:
    context: ContextT
    call_id: str


@dataclass(frozen=True)
class Tool[ContextT]:
    name: str
    description: str  # the model reads it
    args: type[BaseModel]
    # Gets an instance of ``args``. An error that it raises becomes the output of the call.
    run: Callable[[ToolInvocation[ContextT], Any], Awaitable[str]]

    @classmethod
    def of(
        cls,
        args: type[BaseModel],
        run: Callable[[ToolInvocation[ContextT], Any], Awaitable[str]],
    ) -> Self:
        """The tool with the name and the docstring of ``run``."""
        name = run.__name__  # ty: ignore[missing-attribute]  # a Callable declares no name
        return cls(name, getdoc(run) or "", args, run)


@dataclass(frozen=True)
class AgentSpec[ContextT]:
    name: str
    instructions: str | Callable[[ContextT], Awaitable[str]]
    tools: tuple[Tool[ContextT], ...] = ()
    output_type: type[BaseModel] | None = None
    # A call of one of these tools that works ends the turn.
    stop_at: frozenset[str] = frozenset()


@dataclass(frozen=True)
class ModelAnswer:
    """What one call of an agent without tools returned."""

    output: Any  # the text of the reply, or an instance of ``AgentSpec.output_type``
    usage: TokenUsage
    history: list[Item]  # the input and the reply, to ask again


@dataclass(frozen=True)
class ToolCall:
    call_id: str
    name: str
    arguments: str


@dataclass(frozen=True)
class ModelReply:
    """One whole answer of the model in a turn, before its tools run."""

    text: str
    calls: tuple[ToolCall, ...] = ()


@dataclass(frozen=True)
class TurnStep:
    """One thing that happened in a turn."""

    event: StreamEvent | None = None
    finished: ToolCall | None = None
    reply: ModelReply | None = None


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


class Engine(ABC):
    """Run agents with one model.

    ``ModelRunError`` is a permanent failure of a run. ``ModelUnavailableError`` is a failure of
    the model service that can pass.
    """

    @property
    @abstractmethod
    def history_limit(self) -> int | None:
        """The newest session items that a turn loads. ``None``: all of them."""

    @property
    @abstractmethod
    def prompt_cache_seconds(self) -> float:
        """How long a cached prompt stays after its last use. 0: no run waits to fill a cache."""

    @abstractmethod
    async def ask(self, agent: AgentSpec[None], items: str | list[Item]) -> ModelAnswer:
        """One answer of an agent without tools."""

    @abstractmethod
    def stream[ContextT](
        self,
        agent: AgentSpec[ContextT],
        turn: list[Item],
        *,
        context: ContextT,
        session: Session,
        max_turns: int,
    ) -> TurnStream:
        """Run one turn of ``agent`` with its tools, and keep it in ``session``."""
