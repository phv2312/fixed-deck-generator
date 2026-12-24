from dataclasses import dataclass
from typing import Self

from pydantic_ai import CustomEvent
from pydantic_ai.messages import (
    AgentStreamEvent,
    FunctionToolCallEvent,
    FunctionToolResultEvent,
    OutputToolCallEvent,
    OutputToolResultEvent,
    PartDeltaEvent,
    PartStartEvent,
    TextPart,
    TextPartDelta,
)

from decks.agents.models import PlanUpdated, StreamEvent, Token, ToolFinished, ToolStarted
from decks.models.plan import Plan


@dataclass(kw_only=True)
class PlanChanged(CustomEvent):
    """A tool changed the plan."""

    update: PlanUpdated

    @classmethod
    def of(cls, plan: Plan) -> Self:
        return cls(update=PlanUpdated.of(plan))


class ClientEvents:
    """Say what an event of a run is for the client."""

    @staticmethod
    def of(event: AgentStreamEvent) -> StreamEvent | None:
        match event:
            case (
                PartStartEvent(part=TextPart(content=text))
                | PartDeltaEvent(delta=TextPartDelta(content_delta=text))
            ) if text:
                return Token(text=text)
            case FunctionToolCallEvent(part=part) | OutputToolCallEvent(part=part):
                return ToolStarted(name=part.tool_name)
            case FunctionToolResultEvent(part=part) | OutputToolResultEvent(part=part):
                return ToolFinished(name=part.tool_name or "")
            case PlanChanged(update=update):
                return update
            case _:
                return None
