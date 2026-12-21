import asyncio
from collections.abc import AsyncIterator

from agents import (
    RawResponsesStreamEvent,
    RunItemStreamEvent,
    ToolCallItem,
    ToolCallOutputItem,
)
from agents import StreamEvent as SdkStreamEvent
from openai.types.responses import ResponseFunctionToolCall, ResponseTextDeltaEvent

from decks.agents.models import Done, StreamEvent, Token, ToolFinished, ToolStarted


class EventSink:
    def __init__(self) -> None:
        self._queue: asyncio.Queue[StreamEvent | None] = asyncio.Queue()
        self._seen: set[str] = set()

    def has_emitted(self, event_type: str) -> bool:
        return event_type in self._seen

    async def emit(self, event: StreamEvent) -> None:
        self._seen.add(event.type)
        await self._queue.put(event)

    async def close(self) -> None:
        await self._queue.put(Done())
        await self._queue.put(None)

    async def events(self) -> AsyncIterator[StreamEvent]:
        while (event := await self._queue.get()) is not None:
            yield event


class SdkEventMapper:
    def __init__(self) -> None:
        self._calls: dict[str, ResponseFunctionToolCall] = {}

    def map(self, event: SdkStreamEvent) -> StreamEvent | None:
        if isinstance(event, RawResponsesStreamEvent):
            data = event.data
            return Token(text=data.delta) if isinstance(data, ResponseTextDeltaEvent) else None
        if not isinstance(event, RunItemStreamEvent):
            return None
        item = event.item
        if isinstance(item, ToolCallItem) and isinstance(item.raw_item, ResponseFunctionToolCall):
            self._calls[item.raw_item.call_id] = item.raw_item
            return ToolStarted(name=item.raw_item.name)
        if call := self.finished_call(event):
            return ToolFinished(name=call.name)
        return None

    def finished_call(self, event: SdkStreamEvent) -> ResponseFunctionToolCall | None:
        """The tool call that ``event`` has the output of, or ``None``."""
        if not isinstance(event, RunItemStreamEvent):
            return None
        item = event.item
        if not isinstance(item, ToolCallOutputItem) or not isinstance(item.raw_item, dict):
            return None
        return self._calls.get(str(item.raw_item.get("call_id", "")))
